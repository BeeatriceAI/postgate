"""postgate: a fail-closed pre-publish check for social captions.

Standard library only. Reads a rules file (JSON), a caption, and optionally a
first comment, a keyword list and a reviewer-approval file. Exit 0 means every
rule passed; exit 1 prints every reason. It never posts anything.

Checks per platform (all configurable in the rules file):
  * body length limit (URLs can be weighted, as some platforms do)
  * hashtag count range and duplicates
  * line 1 states the subject in plain words before any tag
  * banned phrases (regex)
  * keyword coverage: at least N phrases from your keyword list appear, with
    simple inflection tolerance ("built in public" matches "build in public")
  * optional: a reviewer approval that names the SAME caption (sha256 prefix),
    so any later edit invalidates the approval
Every run can append a receipt row (id, platform, pass, problems) to a JSONL file.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys

__version__ = "0.1.0"
TAG_RE = re.compile(r"(?<![\w&])#([A-Za-z0-9_]{2,})")
URL_RE = re.compile(r"https?://\S+")
_IRREGULAR = {"built": "build", "made": "make", "ran": "run", "wrote": "write", "written": "write",
              "grew": "grow", "grown": "grow"}


def tags(text: str) -> list[str]:
    return [t.lower() for t in TAG_RE.findall(text)]


def _stem(w: str) -> str:
    w = _IRREGULAR.get(w, w)
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > len(suf) + 2 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def phrase_in(phrase: str, text: str) -> bool:
    phrase, text = phrase.lower(), text.lower()
    if phrase in text:
        return True
    words = [_stem(w) for w in re.findall(r"[a-z0-9.]+", text)]
    target = [_stem(w) for w in re.findall(r"[a-z0-9.]+", phrase)]
    n = len(target)
    return n > 0 and any(words[i:i + n] == target for i in range(len(words) - n + 1))


def weighted_len(text: str, url_weight: int | None) -> int:
    if not url_weight:
        return len(text)
    return len(URL_RE.sub("", text)) + url_weight * len(URL_RE.findall(text))


def caption_sha(caption: str) -> str:
    return hashlib.sha256(caption.strip().encode("utf-8")).hexdigest()[:12]


def approval_problems(platform: str, caption: str, approvals: list[dict] | None) -> list[str]:
    if approvals is None:
        return ["no reviewer approval supplied for this exact caption"]
    want = caption_sha(caption)
    for a in approvals:
        if (a.get("caption_sha") == want and str(a.get("platform", "")).lower() == platform
                and str(a.get("verdict", "")).upper() == "APPROVE"):
            return []
    return ["no APPROVE for %s caption sha %s (re-review after any edit)" % (platform, want)]


def check(platform: str, caption: str, rules: dict, first_comment: str = "",
          approvals: list[dict] | None = None, require_approval: bool = False) -> list[str]:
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
    if len(re.sub(r"#\w+", "", first_line).split()) < need_words:
        problems.append("line 1 must state the subject in %d+ plain words before tags" % need_words)
    body = caption + "\n" + first_comment
    for pat in rules.get("banned_patterns", []):
        if re.search(pat, body, re.I):
            problems.append("banned wording: %s" % pat)
    kws = rules.get("keywords", {}).get(p, [])
    need_kw = r.get("min_keywords", 0)
    if need_kw:
        used = [k for k in kws if phrase_in(k, body)]
        if len(used) < need_kw:
            problems.append("%s: uses %d keyword phrases, need %d" % (p, len(used), need_kw))
    if require_approval:
        problems += approval_problems(p, caption, approvals)
    return problems


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="postgate", description=__doc__.split("\n\n")[0])
    ap.add_argument("--rules", required=True, help="rules JSON (see examples/rules.example.json)")
    ap.add_argument("--platform", required=True)
    ap.add_argument("--caption", required=True, help="file holding the caption")
    ap.add_argument("--first-comment", help="file holding the first comment")
    ap.add_argument("--approvals", help="JSONL of {platform, caption_sha, verdict}; makes approval mandatory")
    ap.add_argument("--receipts", help="append a receipt row to this JSONL file")
    ns = ap.parse_args(argv)
    rules = json.loads(pathlib.Path(ns.rules).read_text(encoding="utf-8"))
    cap = pathlib.Path(ns.caption).read_text(encoding="utf-8")
    fc = pathlib.Path(ns.first_comment).read_text(encoding="utf-8") if ns.first_comment else ""
    appr = None
    if ns.approvals and pathlib.Path(ns.approvals).exists():
        appr = [json.loads(x) for x in pathlib.Path(ns.approvals).read_text(encoding="utf-8").splitlines() if x.strip()]
    probs = check(ns.platform, cap, rules, fc, appr, require_approval=bool(ns.approvals))
    rid = hashlib.sha256((ns.platform + cap + fc).encode()).hexdigest()[:12]
    if ns.receipts:
        try:
            with open(ns.receipts, "a", encoding="utf-8") as f:
                f.write(json.dumps({"id": rid, "platform": ns.platform, "caption_sha": caption_sha(cap),
                                    "pass": not probs, "problems": probs}) + "\n")
        except OSError:
            pass
    if probs:
        print("GATE FAIL " + rid)
        for x in probs:
            print(" - " + x)
        return 1
    print("GATE PASS %s  caption sha %s" % (rid, caption_sha(cap)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
