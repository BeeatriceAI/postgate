"""Regression tests for the 2026-12-22 reviews: places where the gate could pass something it
should have stopped."""
import contextlib, copy, hashlib, io, json, os, subprocess, sys, tempfile, threading, unittest
from unittest import mock
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import postgate as pg

EX = os.path.join(HERE, "..", "examples")
with open(os.path.join(EX, "rules.example.json"), encoding="utf-8") as _f:
    RULES = json.load(_f)
GOOD = "We built an open source gate that checks captions before posting. #opensource #localllm"


def approve(caption, first_comment="", verdict="APPROVE", **kw):
    row = {"platform": "x", "caption_sha": pg.caption_sha(caption), "verdict": verdict}
    if first_comment:
        row["first_comment_sha"] = pg.caption_sha(first_comment)
    return dict(row, **kw)


class Approval(unittest.TestCase):
    def gate(self, rows, fc=""):
        return pg.check("x", GOOD, RULES, first_comment=fc, approvals=rows, require_approval=True)

    def test_first_comment_edit_voids_the_approval(self):
        rows = [approve(GOOD, "Repo link in bio.")]
        self.assertEqual(self.gate(rows, "Repo link in bio."), [])
        self.assertTrue(self.gate(rows, "Buy this now."))
        self.assertTrue(self.gate([approve(GOOD)], "Never reviewed."))
        self.assertTrue(self.gate(rows, ""))

    def test_later_reject_beats_an_earlier_approve(self):
        self.assertTrue(self.gate([approve(GOOD), approve(GOOD, verdict="REJECT")]))
        self.assertEqual(self.gate([approve(GOOD, verdict="REJECT"), approve(GOOD)]), [])


    def test_two_captions_with_the_same_short_id_do_not_share_an_approval(self):
        # found by brute force in under a minute: the first 12 characters of both sha256 values are equal
        a = "Built in public: how we test every caption before posting, note 7422943 #ai #dev"
        b = "Built in public: totally different and never reviewed text, note 9201620 #ai #dev"
        self.assertEqual(pg.caption_sha(a)[:12], pg.caption_sha(b)[:12])
        self.assertEqual(pg.approval_problems("x", a, [approve(a)]), [])
        self.assertTrue(pg.approval_problems("x", b, [approve(a)]))

    def test_old_short_approval_is_refused_and_says_why(self):
        full = approve(GOOD, "Repo link in bio.")
        for key in ("caption_sha", "first_comment_sha"):
            old = dict(full, **{key: full[key][:12]})
            found = self.gate([old], "Repo link in bio.")
            self.assertEqual(len(found), 1)
            self.assertIn("full sha256", found[0])
            self.assertEqual(self.gate([old, full], "Repo link in bio."), [])
            self.assertTrue(self.gate([full, dict(old, verdict="REJECT")], "Repo link in bio."))


class Rules(unittest.TestCase):
    def test_misspelt_rule_is_refused_not_ignored(self):
        for path, bad in ((("platforms", "x"), "max_char"), ((), "banned_pattern")):
            r = copy.deepcopy(RULES)
            node = r
            for k in path:
                node = node[k]
            node[bad] = 1
            with self.assertRaises(pg.ConfigError):
                pg.check("x", GOOD, r)

    def test_wrong_types_and_bad_regex_are_refused(self):
        for key, val in (("max_chars", "280"), ("max_chars", True), ("hashtags", [3, 1]), ("hashtags", 3), ("min_keywords", -1)):
            r = copy.deepcopy(RULES)
            r["platforms"]["x"][key] = val
            with self.assertRaises(pg.ConfigError):
                pg.check("x", GOOD, r)
        r = copy.deepcopy(RULES)
        r["banned_patterns"] = ["("]
        with self.assertRaises(pg.ConfigError):
            pg.check("x", GOOD, r)


class Text(unittest.TestCase):
    def test_non_ascii_and_one_letter_hashtags_count(self):
        self.assertEqual(pg.tags("#caf\u00e9 #\u65e5\u672c\u8a9e #x \uff03wide"), ["caf\u00e9", "\u65e5\u672c\u8a9e", "x", "wide"])

    def test_numbers_and_link_fragments_are_not_hashtags(self):
        self.assertEqual(pg.tags("We are #1, see https://example.com/#install"), [])

    def test_keyword_must_be_a_whole_word(self):
        self.assertFalse(pg.phrase_in("ai", "she said it again"))
        self.assertTrue(pg.phrase_in("ai", "Local AI."))
        self.assertTrue(pg.phrase_in("local llm", "Runs any local LLM. Today."))
        self.assertTrue(pg.phrase_in("c++", "Written in C++ today"))

    def test_banned_wording_split_by_invisible_or_wide_characters(self):
        for bad in ("guaranteed\u200b results", "guaran\u00adteed results", "guaranteed\nresults", "guaranteed\u00a0results", "\uff47uaranteed results"):
            self.assertTrue(any("banned" in p for p in pg.check("x", GOOD + " " + bad, RULES)), ascii(bad))

    def test_banned_wording_split_by_variation_selectors_or_blank_letters(self):
        for bad in ("guaran\ufe0fteed results", "guaran\u034fteed results", "guaran\u3164teed results", "guaran\u2800teed results",
                    "guaran\u180bteed results", "guaranteed\u2800results", "guaranteed\u3164results"):
            self.assertTrue(any("banned" in p for p in pg.check("x", GOOD + " " + bad, RULES)), ascii(bad))


class Cli(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = t.name

    def put(self, name, text, enc="utf-8"):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding=enc) as f:
            f.write(text)
        return p

    def run_cli(self, *extra, caption=None, rules=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            rc = pg.main(["--rules", rules or os.path.join(EX, "rules.example.json"), "--platform", "x",
                          "--caption", caption or self.put("c.txt", GOOD)] + list(extra))
        return rc, out.getvalue()

    def test_receipt_that_cannot_be_written_fails_the_gate(self):
        rc, out = self.run_cli("--receipts", os.path.join(self.d, "missing-folder", "r.jsonl"))
        self.assertNotEqual(rc, 0)
        self.assertNotIn("GATE PASS", out)

    def test_a_cut_off_receipt_line_does_not_take_the_next_receipt_with_it(self):
        r = self.put("r.jsonl", '{"id": "whole"}\n{"id": "cut o')      # a run that was stopped while writing
        self.assertEqual(self.run_cli("--receipts", r)[0], 0)
        self.assertEqual(self.run_cli("--receipts", r)[0], 0)
        with open(r, encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(lines[:2], ['{"id": "whole"}', '{"id": "cut o'])      # nothing is rewritten
        self.assertEqual([json.loads(x)["pass"] for x in lines[2:]], [True, True])

    def test_a_misspelt_limit_does_not_let_a_long_caption_pass(self):
        rules = copy.deepcopy(RULES)
        rules["platforms"]["x"]["max_char"] = rules["platforms"]["x"].pop("max_chars")
        rc, out = self.run_cli(caption=self.put("long.txt", GOOD + " word" * 80), rules=self.put("r.json", json.dumps(rules)))
        self.assertNotIn("GATE PASS", out)
        self.assertEqual(rc, 2)

    def test_inputs_it_cannot_read_exit_2_without_a_traceback(self):
        for kw in ({"caption": os.path.join(self.d, "nope.txt")}, {"rules": self.put("r.json", "{oops")}, {"rules": self.put("l.json", "[]")}):
            rc, out = self.run_cli(**kw)
            self.assertEqual(rc, 2, out)
            self.assertIn("GATE ERROR", out)
        rc, out = self.run_cli("--approvals", self.put("a.jsonl", '"just a string"\n'))
        self.assertEqual(rc, 2, out)
        rc, out = self.run_cli("--approvals", os.path.join(self.d, "no-such.jsonl"))
        self.assertEqual(rc, 1, out)                # no file is no approval: refused, though not an error

    def test_an_empty_option_value_does_not_switch_a_check_off(self):
        """`--approvals "$FILE"` with FILE unset gives the gate an empty value."""
        for flag in ("--receipts", "--first-comment", "--approvals"):     # the history check reads the last
            for value in ("", "  "):
                with self.subTest(flag=flag, value=value):
                    rc, out = self.run_cli(flag, value)
                    self.assertNotIn("GATE PASS", out)
                    self.assertEqual(rc, 2, out)
                    self.assertIn(flag + " was given an empty value", out)

    def test_windows_byte_order_mark_does_not_change_the_result(self):
        self.assertEqual(self.run_cli(caption=self.put("bom.txt", GOOD, "utf-8-sig"))[1], self.run_cli()[1])

    def test_a_publisher_that_obeys_the_exit_code_never_posts_a_refused_caption(self):
        posted = []
        for cap in (GOOD, GOOD + " guaranteed results"):
            if self.run_cli(caption=self.put("p.txt", cap))[0] == 0:
                posted.append(cap)
        self.assertEqual(posted, [GOOD])


class Cycle2(unittest.TestCase):
    def test_emoji_and_dashes_are_not_plain_words(self):
        for line in ("\U0001F600 \U0001F525 \U0001F680 \u2728", "- - - -", "\u2014 \u2022 | ..."):
            found = pg.check("x", line + " #opensource\nlocal llm", RULES)
            self.assertTrue(any("line 1" in p for p in found), (line, found))
        self.assertEqual(pg.check("x", GOOD, RULES), [])

    def test_receipt_records_time_version_and_which_rules(self):
        with tempfile.TemporaryDirectory() as d, contextlib.redirect_stdout(io.StringIO()):
            cap, out = os.path.join(d, "c.txt"), os.path.join(d, "r.jsonl")
            with open(cap, "w", encoding="utf-8") as f:
                f.write(GOOD)
            rules = os.path.join(EX, "rules.example.json")
            self.assertEqual(pg.main(["--rules", rules, "--platform", "x", "--caption", cap, "--receipts", out]), 0)
            with open(out, encoding="utf-8") as f:
                row = json.loads(f.read())
            with open(rules, "rb") as f:
                self.assertEqual(row.get("rules_sha"), hashlib.sha256(f.read()).hexdigest())
            self.assertEqual(row.get("version"), pg.__version__)
            self.assertRegex(row.get("utc", ""), r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\+00:00$")

    def test_bare_domain_is_weighted_as_a_link(self):
        rules = {"platforms": {"x": {"max_chars": 30, "url_weight": 23}}}
        for link in ("a.co", "www.a.co.uk", "A.IO/x"):
            self.assertTrue(pg.check("x", "read the new post at %s now" % link, rules), link)
        for text, n in (("see node.js now", 15), ("mail me@a.co", 12), ("a.company", 9)):
            self.assertEqual(pg.weighted_len(text, 23), n, text)

    def test_markdown_marks_do_not_hide_banned_wording(self):
        for text in ("click the **link**", "click the _link_", "click `the` link", "click the ~~link~~"):
            found = pg.check("x", GOOD + " " + text, RULES)
            self.assertTrue(any("banned" in p for p in found), text)


class Cycle2Review(unittest.TestCase):
    """2026-12-22 independent review of the first cycle 2 commit."""
    RULES = {"platforms": {"x": {"max_chars": 60, "url_weight": 23, "hashtags": [0, 2]}}}

    def test_domain_like_hashtags_cannot_slip_past_the_hashtag_rules(self):
        for mark in ("#", "\uff03"):
            text = " ".join(mark + d for d in ("a.ai", "b.ai", "c.ai", "d.ai", "e.ai"))
            self.assertIn("x: 5 hashtags, need 0-2", pg.check("x", "five tags " + text, self.RULES), mark)
            self.assertIn("duplicate hashtags", pg.check("x", "%sopen.ai %sopen.ai" % (mark, mark), self.RULES))
        self.assertEqual(pg.tags("see booking.com/,#one,#two"), ["one", "two"])      # counted as in 0.2.0

    def test_valid_captions_with_domain_like_hashtags_still_pass(self):
        rules = {"platforms": {"x": {"max_chars": 60, "url_weight": 23, "hashtags": [1, 3]}}}
        for text in ("we are live today now #booking.com", "we are live today now \uff03booking.com",
                     "Ya estamos en vivo hoy #opensource.Me gusta"):
            self.assertEqual(pg.check("x", text, rules), [], text)
            self.assertEqual(pg.weighted_len(text, 23), len(text), text)

    def test_a_free_standing_markdown_mark_does_not_hide_banned_wording(self):
        for text in ("click the * link", "click ** the link", "click the ~~ link", "click the\n* link", "click the ` link"):
            found = pg.check("x", GOOD + " " + text, RULES)
            self.assertTrue(any("banned" in p for p in found), text)

    def test_keycaps_and_letter_like_emoji_are_not_plain_words(self):
        for line in ("1\ufe0f\u20e3 2\ufe0f\u20e3 3\ufe0f\u20e3 4\ufe0f\u20e3", "1\u20e3 2\u20e3 3\u20e3 4\u20e3",
                     "\u2122\ufe0f \u2139\ufe0f \u24c2\ufe0f \u2122"):
            found = pg.check("x", line + " #opensource\nlocal llm", RULES)
            self.assertTrue(any("line 1" in p for p in found), (line, found))
        for line in ("We built 4 new gates", "Acme\u2122 ships open tools", "\uff37\uff45 built open tools"):
            self.assertEqual(pg.check("x", line + " #opensource\nlocal llm", RULES), [], line)

    def test_changed_rules_do_not_carry_the_released_version(self):
        self.assertEqual(pg.__version__, "0.3.0.dev0")
        with open(os.path.join(HERE, "..", "pyproject.toml"), encoding="utf-8") as f:
            self.assertIn('version = "%s"' % pg.__version__, f.read())


def banned(pattern, text):
    return bool(pg.check("x", text, {"platforms": {"x": {}}, "banned_patterns": [pattern]}))


class NoSpacesBetweenWords(unittest.TestCase):
    """\\b finds no word edge inside a line of Japanese, Chinese, Thai, Lao, Khmer or Burmese."""
    # a phrase, and a sentence that goes on directly before and after it
    PHRASES = {"Japanese": ("\u5fc5\u305a\u5132\u304b\u308b", "\u3053\u308c\u306f%s\u3088"),
               "Chinese": ("\u4fdd\u8bc1\u8d5a\u94b1", "\u6211\u4eec%s\u7684\u65b9\u6cd5"),
               "Thai": ("\u0e23\u0e31\u0e1a\u0e1b\u0e23\u0e30\u0e01\u0e31\u0e19", "\u0e40\u0e23\u0e32%s\u0e1c\u0e25"),
               "Lao": ("\u0ea3\u0eb1\u0e9a\u0e9b\u0eb0\u0e81\u0eb1\u0e99", "\u0e9e\u0ea7\u0e81%s\u0e9c\u0ebb\u0e99"),
               "Khmer": ("\u1792\u17b6\u1793\u17b6", "\u1799\u17be\u1784%s\u179b\u1791\u17d2\u1792\u1795\u179b"),
               "Burmese": ("\u1021\u102c\u1019\u1001\u1036", "\u1000\u103b\u103d\u1014\u103a%s\u101e\u100a\u103a")}

    def test_a_banned_phrase_is_found_when_more_letters_follow(self):
        for language, (phrase, sentence) in self.PHRASES.items():
            for text in (phrase, sentence % phrase, phrase + sentence % "", sentence % "" + phrase):
                self.assertTrue(banned(r"\b%s\b" % phrase, text), (language, ascii(text)))
            self.assertFalse(banned(r"\b%s\b" % phrase, sentence % ""), language)

    def test_a_latin_phrase_inside_such_a_line_is_found(self):
        self.assertTrue(banned(r"\bguaranteed results\b", "\u3053\u308c\u306fGuaranteed Results\u3067\u3059"))
        self.assertFalse(banned(r"\bai\b", "\u79c1\u306fsaid\u3068\u8a00\u3063\u305f"))

    def test_languages_with_spaces_are_judged_as_before(self):
        for pattern, text in ((r"\bai\b", "she said it again"), (r"\bcure\b", "a secure site"), (r"\bcura\b", "una locura segura"),
                              (r"\b\ubcf4\uc7a5\b", "\uc548\ubcf4\uc7a5\uad00"),                 # Korean: a part of another word
                              (r"\bcaf\b", "un caf\u00e9"), (r"\b\u0434\u043e\u043c\b", "\u0434\u043e\u043c\u0430")):
            self.assertFalse(banned(pattern, text), ascii(text))
        self.assertTrue(banned(r"\bai\b", "Local AI."))

    def test_only_a_real_word_edge_is_widened(self):
        self.assertFalse(banned(r"\\b\u5132", "\u3053\u5132"))                       # a backslash and the letter b
        self.assertTrue(banned(r"\\b\u5132", "\u3053\\b\u5132"))
        for harmless in (r"[]\b]\u5132", r"[^\b\]]\u5132", r"\[\b\u5132", r"(?<=\b\u5132)x", r"(?:\b\u5132){2}", r"(a)?\b\u5132\1"):
            pg.check("x", "\u3053\u5132", {"platforms": {"x": {}}, "banned_patterns": [harmless]})   # no error
        self.assertTrue(banned(r"\[\b\u5132", "[\u5132"))
        self.assertFalse(banned(r"[\b]\u5132", "\u3053\u5132"))                       # a backspace character


class ARejectCounts(unittest.TestCase):
    """2026-12-27 audit: a later REJECT was skipped without a word unless its keys were exactly those of the
    APPROVE, and the gate passed."""
    FC = "Repo link in bio."
    ROW = {"platform": "x", "caption_sha": pg.caption_sha(GOOD), "first_comment_sha": pg.caption_sha(FC)}

    def gate(self, *rows, fc=FC):
        return pg.check("x", GOOD, RULES, first_comment=fc, approvals=list(rows), require_approval=True)

    def reject(self, **change):
        """The keys of the APPROVE with this change; None leaves the key out."""
        return {k: v for k, v in {**self.ROW, "verdict": "REJECT", **change}.items() if v is not None}

    def test_a_reject_that_names_the_post_in_another_way_cancels(self):
        yes = dict(self.ROW, verdict="APPROVE")
        self.assertEqual(self.gate(yes), [])
        cap, fc = self.ROW["caption_sha"], self.ROW["first_comment_sha"]
        for change in ({}, {"platform": None}, {"platform": ""}, {"platform": " X "}, {"caption_sha": cap.upper()},
                       {"caption_sha": " %s\n" % cap}, {"caption_sha": cap[:12]}, {"first_comment_sha": fc.upper()},
                       {"caption_sha": None}, {"first_comment_sha": ""}, {"verdict": "rejected"}, {"verdict": None},
                       {"first_comment_sha": None}):                        # the history check reads the last
            with self.subTest(change):
                self.assertNotEqual(self.gate(yes, self.reject(**change)), [], change)
                self.assertEqual(self.gate(yes, self.reject(**change), yes), [])         # approved again after it

    def test_a_reject_of_another_post_does_not_cancel(self):
        yes = dict(self.ROW, verdict="APPROVE")
        other = pg.caption_sha("another text")
        for change in ({"platform": "threads"}, {"caption_sha": other}, {"caption_sha": other[:12]}, {"first_comment_sha": other},
                       {"caption_sha": other, "first_comment_sha": None}):
            with self.subTest(change):
                self.assertEqual(self.gate(yes, self.reject(**change)), [])
        alone = dict(yes)
        del alone["first_comment_sha"]
        self.assertEqual(self.gate(alone, self.reject(), fc=""), [])       # rejected with a comment, posted without
        self.assertNotEqual(self.gate(alone, self.reject(first_comment_sha=None), fc=""), [])

    def test_a_reject_that_names_no_text_is_an_error_not_a_pass(self):
        yes = dict(self.ROW, verdict="APPROVE")
        for change in ({"caption_sha": None, "first_comment_sha": None}, {"caption_sha": "see above"},
                       {"caption_sha": 7}, {"platform": ["x"]}, {"caption_sha": "", "first_comment_sha": "abc"}):
            with self.subTest(change), self.assertRaises(pg.ConfigError):
                self.gate(yes, self.reject(**change))
        note = {"_note": "reviewed on Monday"}                              # no verdict, no text: only a note
        self.assertEqual(self.gate(note, yes, note), [])
        self.assertEqual(self.gate(yes, {"platform": "threads", "verdict": "REJECT"}), [])

    def test_a_reject_for_a_platform_that_is_not_in_the_rules_is_an_error(self):
        """2026-12-27 review: such a row was taken for one about another platform, and the gate passed."""
        yes, other = dict(self.ROW, verdict="APPROVE"), pg.caption_sha("another text")
        for change in ({"caption_sha": other}, {"platform": "all", "verdict": None}, {"platform": "x, linkedin"}, {"platform": "*"},
                       {"platform": "xx"}, {"platform": "twitter"}, {"platform": "all"}):       # the history check reads the last
            with self.subTest(change):
                try:
                    got = self.gate(yes, self.reject(**{"platform": "all", **change}))
                except pg.ConfigError as e:
                    got = str(e)
                self.assertIn("is not in the rules file", got, "the REJECT was skipped")
        self.assertEqual(self.gate(yes, self.reject(platform="Threads")), [])                   # in the rules: another platform
        self.assertEqual(self.gate(yes, self.reject(platform="all", caption_sha=other, verdict=None)), [])      # only a note
        self.assertEqual(self.gate(yes, dict(yes, platform="all")), [])                         # an APPROVE approves nothing

    def test_only_an_exact_approve_approves(self):
        for change in ({"platform": None}, {"caption_sha": self.ROW["caption_sha"].upper()}, {"first_comment_sha": None}):
            with self.subTest(change):
                self.assertNotEqual(self.gate(self.reject(verdict="APPROVE", **change)), [])


class RepeatedKeys(unittest.TestCase):
    """2026-12-27 audit: JSON keeps the last of two equal keys, so a rule or a REJECT vanished without a word."""
    run_cli, put, setUp = Cli.run_cli, Cli.put, Cli.setUp

    def test_a_repeated_key_is_an_error_not_a_lost_rule(self):
        cap = self.put("c.txt", "guaranteed results " * 30)
        for key, rules in (("banned_patterns", '{"platforms": {"x": {}}, "banned_patterns": ["guaranteed"], "banned_patterns": ["other"]}'),
                           ("max_chars", '{"platforms": {"x": {"max_chars": 280, "max_chars": 2800}}}'),
                           ("x", '{"platforms": {"x": {"max_chars": 280}, "x": {"hashtags": [0, 3]}}}')):
            with self.subTest(key):
                rc, out = self.run_cli(caption=cap, rules=self.put("r.json", rules))
                self.assertNotIn("GATE PASS", out)
                self.assertEqual(rc, 2, out)
                self.assertIn("%r is there more than once" % key, out)

    def test_a_platform_repeated_in_capitals_is_an_error(self):
        """The gate looks up "x", so the limit under "X" would never run."""
        with self.assertRaises(pg.ConfigError):
            pg.check("x", GOOD, {"platforms": {"X": {"max_chars": 5}, "x": {}}})

    def test_a_repeated_verdict_is_an_error_not_an_approval(self):
        row = json.dumps(approve(GOOD, verdict="REJECT"))[:-1] + ', "verdict": "APPROVE"}\n'
        rc, out = self.run_cli("--approvals", self.put("a.jsonl", row))
        self.assertNotIn("GATE PASS", out)
        self.assertEqual(rc, 2, out)

    def test_the_message_says_where_the_repeated_key_is(self):
        rules = self.put("my-rules.json", '{"platforms": {\n "threads": {"max_chars": 5},\n "x": {"max_chars": 5,\n  "max_chars": 9}}}')
        rc, out = self.run_cli(rules=rules)
        self.assertEqual(rc, 2, out)
        self.assertIn("my-rules.json: 'max_chars' is there more than once in platforms.x", out)
        self.assertIn("on lines 2, 3, 4", out)
        row = json.dumps(approve(GOOD))
        rc, out = self.run_cli("--approvals", self.put("my-rows.jsonl", row + "\n\n" + row[:-1] + ', "verdict": "REJECT"}\n'))
        self.assertEqual(rc, 2, out)
        self.assertIn("my-rows.jsonl line 3: 'verdict' is there more than once", out)
        rc, out = self.run_cli("--approvals", self.put("meta.jsonl", row[:-1] + ', "by": [{"n": 1, "n": 2}]}\n'))
        self.assertEqual(rc, 2, out)

    def test_keys_inside_a_note_may_repeat(self):
        rules = self.put("r.json", '{"_notes": {"why": "a", "why": "b", "more": [{"n": 1, "n": 2}]}, "platforms": {"x": {}}}')
        self.assertEqual(self.run_cli(rules=rules)[0], 0)
        row = json.dumps(approve(GOOD))[:-1] + ', "_meta": {"tag": "a", "tag": "b"}}\n'
        self.assertEqual(self.run_cli("--approvals", self.put("a.jsonl", row), rules=rules)[0], 0)

    def test_notes_may_repeat(self):
        rules = self.put("r.json", '{"_note": "one", "_note": "two", "platforms": {"x": {"_note": "a", "_note": "b"}}}')
        self.assertEqual(self.run_cli(rules=rules)[0], 0)


class QuotesAndDashes(unittest.TestCase):
    """2026-12-27 audit: phones, word processors and language models write curly apostrophes and other dashes."""
    ACUTE = "garant\u00eda total"
    SPLIT = "garanti\u0301a total"                 # the same text, the accent as a character of its own

    def test_a_banned_phrase_with_other_quotes_dashes_or_accents_is_found(self):
        for pattern, text in ((self.SPLIT, self.ACUTE), (r"\bclick the link\b", "click the li\x08nk"),
                              (r"\bclick the link\b", "click \x08 the link"),
                              ("\\bdon\u2019t miss out\\b", "Don't miss out"),
                              ('the "best" price', "the \u201cbest\u201d price"),
                              (r"\bmust-have\b", "a must\u2011have deal"), (r"\bmust-have\b", "a must\u2013have deal"),
                              (r"\bmust-have\b", "a **must**\u2212have deal"), (r"\bdon't miss out\b", "Don\u00b4t miss out"),
                              (r"\bdon't miss out\b", "Don\u2019t miss out today")):      # the history check reads the last
            with self.subTest(ascii(text), pattern=ascii(pattern)):
                self.assertTrue(banned(pattern, text), ascii((pattern, text)))

    def test_what_was_found_before_is_still_found(self):
        for pattern, text in ((r"\bdon't miss out\b", "don't miss out"), ("don\u2019t", "Don\u2019t"), (self.ACUTE, self.SPLIT),
                              ("\u2014", "good \u2014 or not"), ("[\u201c\u201d]", "a \u201cword\u201d"), ("\x08", "a\x08b"),
                              ("a\nb", "a\nb"), ("b$", "a\nb")):
            self.assertTrue(banned(pattern, text), ascii((pattern, text)))

    def test_a_rule_about_the_sign_itself_is_judged_as_before(self):
        for pattern, text in (("\u2014", "A must-have deal"), ("[a\u2013z]{4}", "good caption"), ("[\\w.\u2014,]+!", "well - done"),
                              ("'", "it\u2019s here"), (r"\s-\s", "good \u2014 or not"), ('"', "a \u201cword\u201d"), ("\u2019", "it's here")):
            self.assertFalse(banned(pattern, text), ascii((pattern, text)))

    def test_a_pattern_that_only_normalising_would_break_does_not_let_the_text_pass(self):
        rules = {"platforms": {"x": {}}, "banned_patterns": ["(?<=\u0338)x"]}    # NFC joins = and U+0338
        self.assertEqual(pg.check("x", "good caption", rules), [])
        self.assertNotEqual(pg.check("x", "a\u0338x", rules), [])


# What another gate does while it writes a receipt: written out here, so that a change of the lock in postgate.py shows
HOLD = """
import os
def hold(f):
    if os.name == "nt":
        import msvcrt
        os.lseek(f.fileno(), 2 ** 31 - 2, 0)
        msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl
        fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
"""
exec(HOLD)


class ReceiptsAtTheSameTime(unittest.TestCase):
    """2026-12-27 audit: on Windows two gates could write to the same place, so a GATE PASS had no receipt."""
    run_cli, put, setUp = Cli.run_cli, Cli.put, Cli.setUp

    def receipts(self, path):
        with open(path, encoding="utf-8") as f:
            return [json.loads(x) for x in f]

    def test_a_gate_waits_until_the_other_one_has_written_its_receipt(self):
        r, done = self.put("r.jsonl", ""), []
        with open(r, "ab") as other:
            hold(other)                                                                       # noqa: F821
            gate = threading.Thread(target=lambda: done.append(self.run_cli("--receipts", r)), daemon=True)
            gate.start()
            gate.join(1)
            self.assertEqual((len(self.receipts(r)), done), (0, []), "written while another gate was writing")
        gate.join(30)
        self.assertEqual(done[0][0], 0, done)
        self.assertEqual([x["pass"] for x in self.receipts(r)], [True])

    def test_a_receipts_file_that_stays_locked_is_exit_2_not_a_pass(self):
        r = self.put("r.jsonl", "")
        with open(r, "ab") as other, mock.patch.object(pg, "RECEIPT_WAIT_S", 0.2):
            hold(other)                                                                       # noqa: F821
            rc, out = self.run_cli("--receipts", r)
        self.assertEqual(rc, 2, out)
        self.assertNotIn("GATE PASS", out)
        self.assertEqual(self.receipts(r), [])
        self.assertEqual(self.run_cli("--receipts", r)[0], 0)

    def test_a_gate_that_was_killed_while_writing_blocks_nobody(self):
        r = self.put("r.jsonl", "")
        code = HOLD + "import sys, time\nf = open(sys.argv[1], 'ab')\nhold(f)\nprint('held', flush=True)\ntime.sleep(60)"
        p = subprocess.Popen([sys.executable, "-c", code, r], stdout=subprocess.PIPE, text=True)
        self.assertEqual(p.stdout.readline().strip(), "held")
        p.kill()
        p.communicate()
        self.assertEqual(self.run_cli("--receipts", r)[0], 0)
        self.assertEqual(len(self.receipts(r)), 1)

    def lost(self, before=""):
        """Four processes, 150 runs each, one receipts file: how many passes have no receipt."""
        r, runs, gates = os.path.join(self.d, "r%d.jsonl" % len(os.listdir(self.d))), 150, 4
        code = ("import contextlib, io, sys; sys.path.insert(0, sys.argv[1]); import postgate as pg\n" + before + "\npassed = 0\n"
                "for i in range(int(sys.argv[2])):\n    with contextlib.redirect_stdout(io.StringIO()):\n"
                "        passed += pg.main(sys.argv[3:]) == 0\nprint(passed)")
        ps = [subprocess.Popen([sys.executable, "-B", "-c", code, os.path.join(HERE, ".."), str(runs), "--rules",
                                os.path.join(EX, "rules.example.json"), "--platform", "x", "--caption",
                                self.put("c%d.txt" % n, GOOD + " " + "x" * n), "--receipts", r],
                               stdout=subprocess.PIPE, text=True) for n in range(gates)]
        self.assertEqual([int(p.communicate(timeout=100)[0]) for p in ps], [runs] * gates)
        return runs * gates - len(self.receipts(r))

    def test_every_pass_of_gates_run_at_the_same_time_has_its_receipt(self):
        """The real thing, without knowing how the lock works."""
        self.assertEqual(self.lost(), 0)

    @unittest.skipUnless(os.name == "nt", "elsewhere the system itself appends one line after the other")
    def test_without_the_lock_the_same_run_loses_receipts(self):
        """Else the test above would show nothing. Up to five tries, because it depends on timing."""
        self.assertTrue(any(self.lost("pg._lock = lambda f: None; import msvcrt; msvcrt.locking = lambda *a: None") for _ in range(5)))

    def test_a_device_as_receipts_file_still_works(self):
        self.assertEqual(self.run_cli("--receipts", os.devnull)[0], 0)


class TextBehindALink(unittest.TestCase):
    """2026-12-27 audit: with url_weight set, everything up to the next white space counted as the link."""
    RULES = {"platforms": {"x": {"max_chars": 280, "url_weight": 23}}}

    def test_text_directly_behind_a_link_counts_by_its_length(self):
        for link in ("https://example.com/a", "example.com/a"):
            for tail in ("\u4fdd" * 600, "\u3002" + "\u5b57" * 400, "\u00e9" * 600):       # Japanese has no space there
                found = pg.check("x", "\u65b0\u3057\u3044\u8a18\u4e8b\u3067\u3059 " + link + tail, self.RULES)
                self.assertTrue(found, ascii(link + tail[:3]))
        self.assertEqual(pg.weighted_len("https://example.com/a" + "\u4fdd" * 600, 23), 23 + 600)

    def test_no_text_counts_shorter_than_before(self):
        for text, n in (("read https://example.com/a now", 5 + 23 + 4), ("read https://example.com/" + "a" * 600, 5 + 23),
                        ("\u8a18\u4e8b\u306f\u3053\u3061\u3089https://example.com/a\u3067\u3059", 6 + 23 + 2),
                        ("https://\u4f8b\u3048.jp/x", 23 + 7), ("see https:// now", 16), ("a.co/x,b.co", 23)):
            self.assertEqual(pg.weighted_len(text, 23), n, ascii(text))
            self.assertEqual(pg.weighted_len(text, None), len(text))

    def test_a_link_fragment_behind_other_letters_is_still_no_hashtag(self):
        self.assertEqual(pg.tags("https://example.com/\u8a18\u4e8b#install and #real"), ["real"])


class AReasonTheOutputCannotShow(unittest.TestCase):
    """2026-12-27 audit: on Windows a reason with Japanese letters ended with exit 2 and an encoding message."""
    put, setUp = Cli.put, Cli.setUp

    def test_the_reason_is_printed_with_such_letters_escaped(self):
        rules = self.put("r.json", json.dumps({"platforms": {"x": {}}, "banned_patterns": ["\u4fdd\u8a3c"]}))
        caption = self.put("c.txt", "\u6e80\u8db3\u3092\u4fdd\u8a3c\u3057\u307e\u3059")
        for enc, shown in (("cp1252", "\\u4fdd\\u8a3c"), ("ascii", "\\u4fdd\\u8a3c"), ("utf-8", "\u4fdd\u8a3c")):
            p = subprocess.run([sys.executable, "-B", os.path.join(HERE, "..", "postgate.py"), "--rules", rules, "--platform", "x",
                                "--caption", caption], env=dict(os.environ, PYTHONIOENCODING=enc), stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            self.assertEqual(p.returncode, 1, enc + ": " + p.stderr.decode(enc).strip())
            self.assertEqual(p.stdout.decode(enc).splitlines()[1:], [" - banned wording: " + shown], enc)

    def test_a_reason_that_can_be_shown_is_printed_as_before(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            pg._say("caf\u00e9 \u4fdd\u8a3c")
        self.assertEqual(out.getvalue(), "caf\u00e9 \u4fdd\u8a3c\n")


if __name__ == "__main__":
    unittest.main()
