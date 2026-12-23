"""Regression tests for the 2026-12-22 reviews: places where the gate could pass something it
should have stopped."""
import contextlib, copy, hashlib, io, json, os, sys, tempfile, unittest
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


if __name__ == "__main__":
    unittest.main()
