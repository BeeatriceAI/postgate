import contextlib, io, json, os, sys, tempfile, unittest
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import postgate as pg

RULES = json.load(open(os.path.join(HERE, "..", "examples", "rules.example.json"), encoding="utf-8"))
GOOD = "We built an open source gate that checks captions before posting. Local LLM friendly. #opensource #localllm"


class T(unittest.TestCase):
    def test_pass(self):
        self.assertEqual(pg.check("x", GOOD, RULES), [])

    def test_too_long(self):
        self.assertTrue(any("limit" in p for p in pg.check("x", GOOD + " " + "word " * 80, RULES)))

    def test_url_weight(self):
        url = "https://example.com/" + "a" * 100
        cap = GOOD + " " + url
        self.assertEqual(pg.weighted_len(cap, 23), len(GOOD) + 1 + 23)
        self.assertEqual(pg.check("x", cap, RULES), [])

    def test_hashtag_range_and_duplicates(self):
        p = pg.check("x", "We built an open source local llm gate #aa #aa #bb #cc", RULES)
        self.assertTrue(any("hashtags" in x for x in p)); self.assertIn("duplicate hashtags", p)

    def test_line1_needs_words(self):
        self.assertTrue(any("line 1" in x for x in pg.check("x", "Hi #opensource\nopen source local llm", RULES)))

    def test_banned(self):
        self.assertTrue(any("banned" in x for x in pg.check("x", GOOD + " guaranteed results", RULES)))

    def test_keywords_inflection(self):
        self.assertTrue(pg.phrase_in("build in public", "we are building in public today"))
        self.assertTrue(pg.phrase_in("build in public", "Built in public"))
        self.assertFalse(pg.phrase_in("local llm", "nothing here"))

    def test_keyword_shortfall(self):
        p = pg.check("x", "We built a tidy small checking tool today #opensource", RULES)
        self.assertTrue(any("keyword" in x for x in p))

    def test_unknown_platform_and_empty(self):
        self.assertTrue(pg.check("myspace", GOOD, RULES)); self.assertTrue(pg.check("x", "  ", RULES))

    def test_approval_bound_to_caption(self):
        ok = [{"platform": "x", "caption_sha": pg.caption_sha(GOOD), "verdict": "APPROVE"}]
        self.assertEqual(pg.check("x", GOOD, RULES, approvals=ok, require_approval=True), [])
        self.assertTrue(pg.check("x", GOOD + "!", RULES, approvals=ok, require_approval=True))
        self.assertTrue(pg.check("x", GOOD, RULES, approvals=None, require_approval=True))

    def test_cli_exit_codes(self):
        d = os.path.join(HERE, "..", "examples")
        rules = os.path.join(d, "rules.example.json")
        with contextlib.redirect_stdout(io.StringIO()) as out:          # keep the two verdicts out of the test report
            self.assertEqual(pg.main(["--rules", rules, "--platform", "x", "--caption", os.path.join(d, "caption_pass.txt")]), 0)
            self.assertEqual(pg.main(["--rules", rules, "--platform", "x", "--caption", os.path.join(d, "caption_fail.txt")]), 1)
        self.assertEqual([x[:9] for x in out.getvalue().splitlines() if x.startswith("GATE")], ["GATE PASS", "GATE FAIL"])


if __name__ == "__main__":
    unittest.main()
