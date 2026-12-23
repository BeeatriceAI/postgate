"""The outbox folder stays empty unless the gate clearly passed this exact text. The first tests use the
real gate, the others stand-ins for a gate that breaks in some way."""
import contextlib, hashlib, io, json, os, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
EX = os.path.join(ROOT, "examples")
sys.path.insert(0, EX)
import dry_run_publisher as pub

TEXT = "We built an open source gate that checks captions before posting. #opensource #localllm"
PASS = "GATE PASS 0123456789ab  caption sha " + hashlib.sha256(TEXT.encode()).hexdigest()


class Publisher(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d, self.outbox = t.name, os.path.join(t.name, "outbox")
        self.caption = self.put("c.txt", TEXT)
        self.rules = os.path.join(EX, "rules.example.json")

    def put(self, name, text):
        p = os.path.join(self.d, name)
        with open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
        return p

    def sent(self):
        """The content of every file in the outbox, whatever its name."""
        out = []
        for name in os.listdir(self.outbox) if os.path.isdir(self.outbox) else []:
            with open(os.path.join(self.outbox, name), encoding="utf-8", newline="") as f:
                out.append(f.read())
        return out

    def publish(self, *extra, **kw):
        argv = ["--rules", self.rules, "--platform", "x", "--caption", self.caption, "--outbox", self.outbox]
        with contextlib.redirect_stdout(io.StringIO()) as out:
            rc = pub.main(argv + list(extra), **kw)
        return rc, out.getvalue()

    def assertNothingSent(self, want_rc, result):
        self.assertEqual(self.sent(), [])
        self.assertEqual(result[0], want_rc, result[1])
        self.assertIn("NOT PUBLISHED", result[1])

    def fake(self, code, *extra):
        """Publish behind a stand-in gate that runs this Python code."""
        return self.publish(*extra, gate=[sys.executable, "-c", "import os, sys, time\n" + code])

    # ---- the real gate

    def test_a_caption_that_passes_is_published_once_with_the_exact_text(self):
        self.assertEqual(self.publish()[0], 0)
        self.assertEqual(self.sent(), [TEXT])
        rc, out = self.publish()                    # a second run does not publish it again
        self.assertEqual((rc, self.sent()), (2, [TEXT]), out)

    def test_a_caption_that_breaks_a_rule(self):
        self.caption = self.put("bad.txt", TEXT + " guaranteed results")
        self.assertNothingSent(1, self.publish())

    def test_approval_missing_or_for_other_text(self):
        self.assertNothingSent(1, self.publish("--approvals", os.path.join(self.d, "none.jsonl")))
        row = {"platform": "x", "caption_sha": hashlib.sha256(TEXT.encode()).hexdigest(), "verdict": "APPROVE"}
        approvals = self.put("a.jsonl", json.dumps(row) + "\n")
        self.caption = self.put("edited.txt", TEXT + " Edited after the review.")
        self.assertNothingSent(1, self.publish("--approvals", approvals))
        self.caption = self.put("c.txt", TEXT)
        self.assertEqual(self.publish("--approvals", approvals)[0], 0)
        self.assertEqual(self.sent(), [TEXT])

    def test_broken_rules_file_or_receipt_that_cannot_be_written(self):
        self.assertNothingSent(2, self.publish("--receipts", os.path.join(self.d, "no-folder", "r.jsonl")))
        self.rules = self.put("r.json", "{oops")
        self.assertNothingSent(2, self.publish())

    def test_caption_that_cannot_be_read(self):
        self.caption = os.path.join(self.d, "nope.txt")
        self.assertNothingSent(2, self.publish())

    # ---- a gate that breaks

    def test_the_stand_in_gate_can_pass(self):
        """Without this the tests below could be right for the wrong reason."""
        self.assertEqual(self.fake("print(%r)" % PASS)[0], 0)
        self.assertEqual(self.sent(), [TEXT])

    def test_gate_says_pass_but_exits_with_an_error(self):
        for code in ("sys.exit(1)", "sys.exit(2)", "sys.exit(77)", "raise RuntimeError('crash')"):
            self.assertNothingSent(2, self.fake("print(%r, flush=True)\n%s" % (PASS, code)))

    def test_gate_is_killed_after_it_printed_pass(self):
        self.assertNothingSent(2, self.fake("print(%r, flush=True)\nos.kill(os.getpid(), 15)" % PASS))

    def test_gate_hangs_after_it_printed_pass(self):
        self.assertNothingSent(2, self.fake("print(%r, flush=True)\ntime.sleep(60)" % PASS, "--timeout", "1"))

    def test_gate_cannot_be_started(self):
        self.assertNothingSent(2, self.publish(gate=[os.path.join(self.d, "no-such-program")]))

    def test_gate_exits_0_with_output_that_is_not_a_clear_pass(self):
        other = PASS[:-64] + "0" * 64
        for text in ("", "OK", "GATE FAIL 0123456789ab", PASS[:-1], PASS + "0", other, PASS + "\n" + PASS,
                     PASS + "\nGATE FAIL 0123456789ab", "note: " + PASS):
            self.assertNothingSent(2, self.fake("print(%r)" % text))
        self.assertNothingSent(2, self.fake("sys.stdout.buffer.write(b'\\xff\\xfe\\x00' + %r)" % PASS.encode()))

    # ---- the text changes, or the outbox fails

    def test_caption_file_changed_while_the_gate_runs(self):
        """What is published is the text that was checked, not what the file holds afterwards."""
        code = "open(%r, 'w').write('never reviewed')\nprint(%r)" % (self.caption, PASS)
        self.assertEqual(self.fake(code)[0], 0)
        self.assertEqual(self.sent(), [TEXT])

    def test_outbox_write_that_fails_leaves_nothing_behind(self):
        with mock.patch.object(pub.os, "fsync", side_effect=OSError("disk full")):
            self.assertNothingSent(2, self.publish())


if __name__ == "__main__":
    unittest.main()
