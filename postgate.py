"""postgate: a fail-closed pre-publish check for social captions.

Standard library only. Reads a rules file (JSON), a caption, and optionally a
first comment, a keyword list and a reviewer-approval file. Exit 0 means every
rule passed; exit 1 prints every reason; exit 2 means the check could not run (unreadable
input, or a rules file with an unknown or wrong setting). It never posts anything.

Checks per platform (all configurable in the rules file):
  * body length limit (URLs can be weighted, as some platforms do)
  * hashtag count range and duplicates
  * line 1 states the subject in plain words before any tag
  * banned phrases (regex)
  * keyword coverage: at least N phrases from your keyword list appear, with
    simple inflection tolerance ("built in public" matches "build in public")
  * optional: a reviewer approval that names the SAME caption and first comment
    (full sha256), so any later edit invalidates the approval; the last row wins
Every run can append a receipt row (id, platform, pass, problems) to a JSONL file.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import pathlib
import random
import re
import stat
import sys
import time
import unicodedata

__version__ = "0.3.0.dev0"
TAG_RE = re.compile(r"(?<![\w&])[#\uff03](\w*[^\W\d]\w*)")   # any script; "#1" is not a tag
WORD_RE = re.compile(r"\w+(?:\.\w+)*")
URL_RE = re.compile(r"https?://\S+")
# What url_weight replaces: a link up to the first character that is not plain ASCII, so that text written
# directly behind it (usual in Japanese and Chinese) keeps its length. Also a link typed without http://,
# only for these endings; a platform may link others.
LINK_RE = re.compile(r"https?://(?=\S)[!-~]*|(?<![\w@./#\uff03-])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+"
                     r"(?:com|net|org|io|ai|co|app|dev|me|uk)(?![\w-])(?:/[!-~]*)?", re.I)
_IRREGULAR = {"built": "build", "made": "make", "ran": "run", "wrote": "write", "written": "write",
              "grew": "grow", "grown": "grow"}


TOP_KEYS = {"platforms", "keywords", "banned_patterns", "min_plain_words_line1"}
PLATFORM_KEYS = {"max_chars", "url_weight", "hashtags", "tags_in_first_comment", "min_keywords"}


class ConfigError(ValueError):
    """The rules or approvals cannot be trusted, so nothing can pass."""


def _need(ok: bool, why: str) -> None:
    if not ok:
        raise ConfigError(why)


def _count(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool) and v >= 0


def _strings(v) -> bool:
    return isinstance(v, list) and all(isinstance(x, str) and x.strip() for x in v)


class _Twice(dict):
    """A JSON object that has a key more than once."""
    key = ""


def _object(pairs):
    names = [k for k, _ in pairs if not k.startswith("_")]
    twice = [k for k in names if names.count(k) > 1] if len(set(names)) < len(names) else []
    if not twice:
        return dict(pairs)
    out = _Twice(pairs)
    out.key = twice[0]
    return out


def _load(text: str, name: str):
    """json.loads keeps the last of two equal keys, so a rule or a REJECT could vanish: that is an error here,
    except for notes (keys that start with "_") and inside them."""
    out = json.loads(text, object_pairs_hook=_object)
    todo = [(out, "")]
    while todo:
        v, where = todo.pop()
        if isinstance(v, _Twice):
            lines = [str(n) for n, x in enumerate(text.split("\n"), 1) if re.search(re.escape(json.dumps(v.key)) + r"\s*:", x)]
            raise ConfigError("%s: %r is there more than once%s%s" % (name, v.key, " in " + where[1:] if where else "",
                              " (this key is on lines %s)" % ", ".join(lines) if len(lines) > 1 else ""))
        if isinstance(v, dict):
            todo += [(x, where + "." + k) for k, x in v.items() if not k.startswith("_")]
        elif isinstance(v, list):
            todo += [(x, where) for x in v]
    return out


def validate_rules(rules) -> None:
    """Refuse a rules file with an unknown or wrong setting: a misspelt rule is a rule that never
    runs. Keys that start with "_" are notes."""
    def known(d, allowed, where):
        _need(isinstance(d, dict), "%s must be a JSON object" % where)
        bad = sorted(k for k in d if k not in allowed and not k.startswith("_"))
        _need(not bad, "unknown setting in %s: %s" % (where, ", ".join(bad)))

    known(rules, TOP_KEYS, "rules")
    _need(isinstance(rules.get("platforms"), dict) and rules["platforms"], "rules need a non-empty 'platforms' object")
    _need(_count(rules.get("min_plain_words_line1", 0)), "min_plain_words_line1 must be a whole number")
    _need(_strings(rules.get("banned_patterns", [])), "banned_patterns must be a list of strings")
    for pat in rules.get("banned_patterns", []):
        try:
            re.compile(pat)
        except re.error as e:
            raise ConfigError("banned pattern %r is not a valid regex: %s" % (pat, e))
    kws = rules.get("keywords", {})
    _need(isinstance(kws, dict) and all(_strings(v) for v in kws.values()), "keywords must map a platform to a list of strings")
    _need(len({p.lower() for p in rules["platforms"]}) == len(rules["platforms"]), "two platforms differ only in letter case")
    for name, r in rules["platforms"].items():
        known(r, PLATFORM_KEYS, "platform %r" % name)
        for k in ("max_chars", "url_weight", "min_keywords"):
            _need(_count(r.get(k, 0)), "%s.%s must be a whole number" % (name, k))
        h = r.get("hashtags", [0, 0])
        _need(isinstance(h, list) and len(h) == 2 and all(_count(x) for x in h) and h[0] <= h[1],
              "%s.hashtags must be [lowest, highest]" % name)
        _need(isinstance(r.get("tags_in_first_comment", False), bool), "%s.tags_in_first_comment must be true or false" % name)


def tags(text: str) -> list[str]:
    return [t.lower() for t in TAG_RE.findall(URL_RE.sub(" ", text))]


# Unicode Default_Ignorable_Code_Point outside category Cf, after NFKC; and letters that look like a blank
_INVISIBLE = re.compile("[\u034f\u17b4\u17b5\u180b-\u180f\ufe00-\ufe0f\u2065\ufff0-\ufff8\U000e0000-\U000e0fff]")
_BLANK = re.compile("[\u115f\u1160\u2800\u3164\uffa0]")


def plain(text: str, blank: str = " ") -> str:
    """Text as a reader sees it: no invisible characters, full-width letters folded, single spaces.
    blank replaces the letters that look like a space."""
    text = _BLANK.sub(blank, _INVISIBLE.sub("", unicodedata.normalize("NFKC", text)))
    return " ".join("".join(c for c in text if unicodedata.category(c) != "Cf").split())


_SIGNS = dict([(ord(c), "'") for c in "\u2018\u2019\u201b\u02bc\u2032\u00b4"] + [(ord(c), '"') for c in "\u201c\u201d\u201e\u201f\u2033"]
              + [(ord(c), "-") for c in "\u2010\u2011\u2012\u2013\u2014\u2015\u2212\ufe58"])


def typed(text: str) -> str:
    """Text as typed on a plain keyboard: straight quotes, "-" for every dash, no control characters."""
    return "".join(c for c in text.translate(_SIGNS) if c.isspace() or unicodedata.category(c) != "Cc")


def plain_words(line: str) -> list[str]:
    """The words of a line: no tags, and nothing that is only an emoji or a symbol. Keycaps and
    symbols are dropped before NFKC, which would turn some of them into digits or letters."""
    line = re.sub("[0-9#*]\u20e3", "", _INVISIBLE.sub("", line))
    line = "".join(c for c in line if c != "\u2139" and unicodedata.category(c) != "So")
    return [w for w in re.sub(r"#\w+", "", plain(line)).split() if any(c.isalnum() for c in w)]


def _stem(w: str) -> str:
    w = _IRREGULAR.get(w, w)
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def phrase_in(phrase: str, text: str) -> bool:
    phrase, text = phrase.lower(), text.lower()
    if re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text):
        return True
    words = [_stem(w) for w in WORD_RE.findall(text)]
    target = [_stem(w) for w in WORD_RE.findall(phrase)]
    n = len(target)
    return n > 0 and any(words[i:i + n] == target for i in range(len(words) - n + 1))


def weighted_len(text: str, url_weight: int | None) -> int:
    if not url_weight:
        return len(text)
    return len(LINK_RE.sub("", text)) + url_weight * len(LINK_RE.findall(text))


def caption_sha(caption: str) -> str:
    """Full sha256 of the text without white space at its two ends. A shortened one can be collided."""
    return hashlib.sha256(caption.strip().encode("utf-8")).hexdigest()


def _shortened(got, want) -> bool:
    """got is want, or an old shortened form of it."""
    return got == want or (isinstance(got, str) and isinstance(want, str) and len(got) >= 8 and want.startswith(got))


def _cancels(row: dict, platform: str, want: str, want_fc: str | None, known=None) -> bool:
    """For a row that is not an APPROVE, such as REJECT: true if nothing in it points to another post.
    A key that is left out or empty fits any post, letter case does not count, and a shortened sha is
    enough. A verdict that names no text it could be compared with is an error, never skipped, and so is
    one for a platform that is not known (the platforms of the rules; None: the caller cannot tell)."""
    names = [row.get(k) for k in ("platform", "caption_sha", "first_comment_sha")]
    where, *shas = [("" if v is None else str(v)).strip().lower() for v in names]
    ours = where in ("", platform)
    if not ours and isinstance(names[0], str) and (known is None or where in known):
        return False                                    # about another platform
    given = [(sha, own) for sha, own in zip(shas, (want, want_fc)) if sha]
    readable = bool(given) and all(re.fullmatch("[0-9a-f]{8,64}", sha) for sha, _ in given)
    fits = readable and all(own is not None and own.startswith(sha) for sha, own in given)
    # without a verdict it may be a note: only an error if it is about this very text
    _need(ours or not (row.get("verdict") or fits), "an approvals row with the verdict %r is for the platform %r, which is not in "
          "the rules file: name one that is, or leave the platform out if it is for all" % (row.get("verdict"), names[0]))
    _need(readable or not row.get("verdict"), "an approvals row with the verdict %r does not say which text it is for: it needs "
          "the sha256 of the caption or of the first comment" % row.get("verdict"))
    return fits


def approval_problems(platform: str, caption: str, approvals: list[dict] | None, first_comment: str = "", known=None) -> list[str]:
    """known: the platforms in the rules, in small letters. Without it, a REJECT for a misspelt platform is not noticed."""
    if approvals is None:
        return ["no reviewer approval supplied for this exact caption"]
    want = caption_sha(caption)
    want_fc = caption_sha(first_comment) if first_comment.strip() else None
    verdict = None
    for a in approvals:                 # in file order: a later verdict replaces an earlier one
        _need(isinstance(a, dict), "every approval row must be a JSON object")
        if str(a.get("verdict", "")).upper() != "APPROVE":     # only an APPROVE has to name everything exactly
            if _cancels(a, platform, want, want_fc, known):
                verdict = str(a.get("verdict") or "").upper()
            continue
        if str(a.get("platform", "")).lower() != platform:
            continue
        got = (a.get("caption_sha"), a.get("first_comment_sha"))
        if got == (want, want_fc):
            verdict = str(a.get("verdict", "")).upper()
        elif _shortened(got[0], want) and _shortened(got[1], want_fc):
            verdict = "OLD"
    if verdict == "APPROVE":
        return []
    what = "%s caption sha %s" % (platform, want) + (", first comment sha %s" % want_fc if want_fc else "")
    if verdict == "OLD":
        return ["the approval for %s has a shortened sha, as version 0.1.0 wrote it; approve again with the full sha256" % what]
    if verdict:
        return ["latest verdict for %s is %s, not APPROVE" % (what, verdict)]
    return ["no APPROVE for %s (re-review after any edit)" % what]


# Scripts written without spaces between words: Thai, Lao, Burmese, Khmer, Japanese, Chinese. There \b
# finds no edge between two letters, so a banned \bphrase\b was only seen next to punctuation.
_UNSPACED = ("[\u0e00-\u0eff\u1000-\u109f\ua9e0-\ua9ff\uaa60-\uaa7f\u1780-\u17ff\u3005-\u3007\u3040-\u30ff\u31f0-\u31ff"
             "\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff\uff66-\uff9f\U00020000-\U0003ffff]")
_EDGE = r"(?:\b|(?<=%s)|(?=%s))" % (_UNSPACED, _UNSPACED)


def widened(pattern: str) -> str:
    """The pattern, with \\b also true next to a letter of those scripts. In a text without such letters
    it finds the same as before. "\\\\b" and "[\\b]" are no word edges and stay."""
    out, in_class, start = [], False, 0
    for m in re.finditer(r"\\.|.", pattern, re.S):
        t = m.group()
        if in_class:
            in_class = t != "]" or m.start() == start          # "[]" and "[^]": the first bracket is a letter
        elif t == "[":
            in_class, start = True, m.end() + pattern.startswith("^", m.end())
        elif t == r"\b":
            t = _EDGE
        out.append(t)
    return "".join(out)


def spellings(pattern: str) -> list[str]:
    """The pattern; with accents joined to their letters; and with a curly apostrophe between two letters
    made straight. Other signs in it stay: a rule against the long dash must not become one against "-"."""
    joined = unicodedata.normalize("NFC", pattern)
    out = [pattern]
    for form in (joined, re.sub("(?<=[^\\W\\d_])[\u2019\u02bc](?=[^\\W\\d_])", "'", joined)):
        try:
            re.compile(form)
        except re.error:                                # joined over a regex sign; the pattern itself is still searched
            continue
        out.append(form)
    return list(dict.fromkeys(out))


def check(platform: str, caption: str, rules: dict, first_comment: str = "",
          approvals: list[dict] | None = None, require_approval: bool = False) -> list[str]:
    validate_rules(rules)
    p = platform.lower()
    plat = rules.get("platforms", {})
    if p not in plat:
        return ["unknown platform %r (not in rules file)" % platform]
    r = plat[p]
    problems: list[str] = []
    if not caption.strip():
        return ["caption is empty"]
    n = weighted_len(caption, r.get("url_weight"))
    if "max_chars" in r and n > r["max_chars"]:
        problems.append("%s: caption is %d characters, limit %d" % (p, n, r["max_chars"]))
    found = tags(caption) + (tags(first_comment) if r.get("tags_in_first_comment") else [])
    lo, hi = r.get("hashtags", [0, 99])
    if not lo <= len(found) <= hi:
        problems.append("%s: %d hashtags, need %d-%d" % (p, len(found), lo, hi))
    if len(set(found)) != len(found):
        problems.append("duplicate hashtags")
    first_line = caption.strip().splitlines()[0]
    need_words = rules.get("min_plain_words_line1", 0)
    if len(plain_words(first_line)) < need_words:
        problems.append("line 1 must state the subject in %d+ plain words before tags" % need_words)
    body = caption + "\n" + first_comment

    def forms(text):
        seen = [text, plain(text), plain(text, blank="")]
        seen += [" ".join(re.sub(r"[*_`~]", "", t).split()) for t in seen[1:]]    # markdown marks
        return seen

    as_written, as_typed = forms(body), forms(typed(body))
    for pat in rules.get("banned_patterns", []):
        # a pattern without letters or digits is about a sign, such as a straight quote: only the text as written counts
        about_words = any(c.isalnum() for c in re.sub(r"\\.|\{[\d,]*\}", "", pat))
        seen = list(dict.fromkeys(as_written + (as_typed if about_words else [])))
        if any(re.search(form, t, re.I) for p in spellings(pat) for form in (p, widened(p)) for t in seen):
            problems.append("banned wording: %s" % pat)
    kws = rules.get("keywords", {}).get(p, [])
    need_kw = r.get("min_keywords", 0)
    if need_kw:
        used = [k for k in kws if phrase_in(k, body)]
        if len(used) < need_kw:
            problems.append("%s: uses %d keyword phrases, need %d" % (p, len(used), need_kw))
    if require_approval:
        problems += approval_problems(p, caption, approvals, first_comment, {name.lower() for name in plat})
    return problems


def _text(path: str) -> str:
    return pathlib.Path(path).read_text(encoding="utf-8-sig")     # Windows editors may add a byte order mark


def _cut_off(path: str) -> bool:
    """True if the file ends inside a line: a run was stopped while writing its receipt."""
    p = pathlib.Path(path)
    if not p.is_file() or not p.stat().st_size:          # a new file, or a device or pipe
        return False
    with p.open("rb") as f:
        f.seek(-1, 2)
        return f.read(1) != b"\n"


RECEIPT_WAIT_S = 10.0
_LOCK_AT = 2 ** 31 - 2           # Windows: the locked byte, far behind the end, so that anybody can still read the file


def _lock(f) -> None:
    """Wait until no other gate writes to this receipts file. The system frees the lock if the holder dies."""
    end = time.monotonic() + RECEIPT_WAIT_S
    while True:
        try:
            if os.name == "nt":
                import msvcrt
                os.lseek(f.fileno(), _LOCK_AT, 0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except (BlockingIOError, PermissionError):               # held by another gate
            if time.monotonic() > end:
                raise TimeoutError("another program kept the receipts file locked for %g seconds" % RECEIPT_WAIT_S)
        time.sleep(random.uniform(0.001, 0.01))


def _append_line(path: str, line: str) -> None:
    """Without the lock, two gates on Windows can write to the same place, and one receipt is gone."""
    with open(path, "ab") as f:
        alone = stat.S_ISREG(os.fstat(f.fileno()).st_mode)       # a device or a pipe has no lines to lose
        if alone:
            _lock(f)
        end = os.linesep.encode("ascii")
        f.write((end if _cut_off(path) else b"") + line.encode("utf-8") + end)     # after a cut-off line: a new one
        f.flush()
        if alone and os.name == "nt":                            # elsewhere the lock ends when the file is closed
            import msvcrt
            os.lseek(f.fileno(), _LOCK_AT, 0)
            msvcrt.locking(f.fileno(), msvcrt.LK_UNLCK, 1)


def _say(line: str) -> None:
    """Print a line. A letter that the output cannot show (Japanese on a Windows console or in a file with
    another encoding) is written as \\uXXXX: before, the reasons were lost and the run ended with exit 2."""
    enc = getattr(sys.stdout, "encoding", None) or "utf-8"
    print(line.encode(enc, "backslashreplace").decode(enc))


def main(argv=None) -> int:
    try:
        return _run(argv)
    except (OSError, ValueError) as e:       # ConfigError, bad JSON and bad UTF-8 are ValueErrors
        print("GATE ERROR (nothing passed): %s" % e, file=sys.stderr)
        return 2


def _run(argv) -> int:
    ap = argparse.ArgumentParser(prog="postgate", description=__doc__.split("\n\n")[0])
    ap.add_argument("--rules", required=True, help="rules JSON (see examples/rules.example.json)")
    ap.add_argument("--platform", required=True)
    ap.add_argument("--caption", required=True, help="file holding the caption")
    ap.add_argument("--first-comment", help="file holding the first comment")
    ap.add_argument("--approvals", help="JSONL of {platform, caption_sha, first_comment_sha, verdict}; makes approval mandatory")
    ap.add_argument("--version", action="version", version="postgate " + __version__)
    ap.add_argument("--receipts", help="append a receipt row to this JSONL file")
    ns = ap.parse_args(argv)
    # an unset shell variable arrives as "": refuse it, or the check it names would be skipped
    for flag, value in (("--first-comment", ns.first_comment), ("--approvals", ns.approvals), ("--receipts", ns.receipts)):
        _need(value is None or value.strip(), "%s was given an empty value" % flag)
    rules_bytes = pathlib.Path(ns.rules).read_bytes()     # read once: the hash is of what was applied
    rules = _load(rules_bytes.decode("utf-8-sig"), ns.rules)
    cap = _text(ns.caption)
    fc = _text(ns.first_comment) if ns.first_comment else ""
    appr = None
    if ns.approvals and pathlib.Path(ns.approvals).exists():
        appr = [_load(x, "%s line %d" % (ns.approvals, n)) for n, x in enumerate(_text(ns.approvals).split("\n"), 1) if x.strip()]
    probs = check(ns.platform, cap, rules, fc, appr, require_approval=bool(ns.approvals))
    rid = hashlib.sha256((ns.platform + cap + fc).encode()).hexdigest()[:12]
    if ns.receipts:
        # a receipt that was asked for and cannot be written is an error (exit 2), not a pass
        row = {"id": rid, "platform": ns.platform, "caption_sha": caption_sha(cap),
               "utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
               "rules_sha": hashlib.sha256(rules_bytes).hexdigest(), "version": __version__}
        if fc.strip():
            row["first_comment_sha"] = caption_sha(fc)
        _append_line(ns.receipts, json.dumps(dict(row, **{"pass": not probs, "problems": probs})))
    if probs:
        print("GATE FAIL " + rid)
        for x in probs:
            _say(" - " + x)
        return 1
    print("GATE PASS %s  caption sha %s%s" % (rid, caption_sha(cap),
                                              "  first comment sha " + caption_sha(fc) if fc.strip() else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
