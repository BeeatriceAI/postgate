"""FAIL-CLOSED.md: each way a run can fail to check a caption, run through the command line.
None may end with exit 0. The table in the document is the list below."""
import contextlib, io, json, os, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
import postgate as pg

RULES = {"platforms": {"x": {"max_chars": 100}}}
CAPTION = "we built a small gate today"


SHA = pg.caption_sha(CAPTION)
APPROVED = json.dumps({"platform": "x", "caption_sha": SHA, "verdict": "APPROVE"}) + "\n"


def rules(**platform):
    return json.dumps({"platforms": {"x": platform}})


# name, files to write (None = leave the file out), extra options, platform, exit code
CASES = [
    ("rules file missing", {"rules": None}, [], "x", 2),
    ("rules file is not JSON", {"rules": "{"}, [], "x", 2),
    ("rules file is empty", {"rules": ""}, [], "x", 2),
    ("rules file has no platforms", {"rules": "{}"}, [], "x", 2),
    ("misspelt setting", {"rules": rules(max_char=1)}, [], "x", 2),
    ("limit given as text", {"rules": rules(max_chars="100")}, [], "x", 2),
    ("banned pattern is not a regex", {"rules": '{"platforms": {"x": {}}, "banned_patterns": ["("]}'}, [], "x", 2),
    ("the same setting twice", {"rules": '{"platforms": {"x": {"max_chars": 5, "max_chars": 100}}}'}, [], "x", 2),
    ("caption file missing", {"caption": None}, [], "x", 2),
    ("caption is not UTF-8", {"caption": b"\xff\xfe\xfa"}, [], "x", 2),
    ("caption is empty", {"caption": "  \n"}, [], "x", 1),
    ("platform not in the rules", {}, [], "threads", 1),
    ("first comment file missing", {}, ["--first-comment", "{first}"], "x", 2),
    ("approvals file missing", {}, ["--approvals", "{approvals}"], "x", 1),
    ("approvals file empty", {"approvals": ""}, ["--approvals", "{approvals}"], "x", 1),
    ("approvals file is not JSON", {"approvals": "APPROVE"}, ["--approvals", "{approvals}"], "x", 2),
    ("approval row is not an object", {"approvals": '"APPROVE"'}, ["--approvals", "{approvals}"], "x", 2),
    ("approval without a caption hash", {"approvals": '{"platform": "x", "verdict": "APPROVE"}'}, ["--approvals", "{approvals}"], "x", 1),
    ("the same key twice in an approval row", {"approvals": '{"verdict": "REJECT", ' + APPROVED[1:]}, ["--approvals", "{approvals}"], "x", 2),
    ("REJECT after the APPROVE, with other keys", {"approvals": APPROVED + '{"caption_sha": "%s", "verdict": "REJECT"}' % SHA.upper()},
     ["--approvals", "{approvals}"], "x", 1),
    ("REJECT for a platform that is not in the rules", {"approvals": APPROVED + '{"platform": "all", "caption_sha": "%s", "verdict": "REJECT"}' % SHA},
     ["--approvals", "{approvals}"], "x", 2),
    ("REJECT that names no text", {"approvals": APPROVED + '{"platform": "x", "verdict": "REJECT"}'}, ["--approvals", "{approvals}"], "x", 2),
    ("empty --approvals value", {}, ["--approvals", ""], "x", 2),
    ("empty --first-comment value", {}, ["--first-comment", ""], "x", 2),
    ("empty --receipts value", {}, ["--receipts", ""], "x", 2),
    ("receipt cannot be written", {}, ["--receipts", "{folder}"], "x", 2),
]


def run(files, extra, platform):
    with tempfile.TemporaryDirectory() as d:
        paths = {n: os.path.join(d, n) for n in ("rules", "caption", "first", "approvals")}
        paths["folder"] = d
        for name, content in dict({"rules": json.dumps(RULES), "caption": CAPTION}, **files).items():
            if content is not None:
                with open(paths[name], "wb") as f:
                    f.write(content if isinstance(content, bytes) else content.encode("utf-8"))
        argv = ["--rules", paths["rules"], "--platform", platform, "--caption", paths["caption"]]
        argv += [x.format(**paths) if x else x for x in extra]
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = pg.main(argv)
        return code, out.getvalue()


class FailClosed(unittest.TestCase):
    def test_the_plain_case_passes(self):
        self.assertEqual(run({}, [], "x")[0], 0)
        self.assertEqual(run({"approvals": APPROVED}, ["--approvals", "{approvals}"], "x")[0], 0)

    def test_no_case_passes_and_each_ends_as_documented(self):
        for name, files, extra, platform, want in CASES:
            with self.subTest(name):
                code, out = run(files, extra, platform)
                self.assertEqual(code, want, out)
                self.assertNotIn("GATE PASS", out)

    def test_the_document_is_the_list_that_is_run(self):
        with open(os.path.join(ROOT, "FAIL-CLOSED.md"), encoding="utf-8") as f:
            rows = [x.strip() for x in f if x.startswith("| ") and x.strip().endswith(("| 1 |", "| 2 |"))]
        self.assertEqual(rows, ["| %s | %d |" % (c[0], c[-1]) for c in CASES])


if __name__ == "__main__":
    unittest.main()
