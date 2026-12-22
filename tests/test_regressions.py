"""Regression tests for defects found in the 2026-12-22 review: places where the gate could pass
something it should have stopped. Each one failed on 0.1.0."""
import contextlib, copy, io, json, os, sys, tempfile, unittest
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


if __name__ == "__main__":
    unittest.main()
