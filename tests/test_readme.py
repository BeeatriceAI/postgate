"""Run every command in the README's ```console blocks and compare the printed output, so the examples
cannot go stale. A line of "..." in the README stands for any text."""
import os, re, shlex, shutil, subprocess, sys, tempfile, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, ROOT)
import postgate  # noqa: E402


class ReadmeExamples(unittest.TestCase):
    def test_the_way_out_for_a_longer_word(self):
        """The pattern that the README gives, with made-up sentences."""
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            given = re.search(r"`(\\b保証\(\?!人\)\\b)`", f.read())
        self.assertTrue(given, "README gives no way out for a longer word")
        for text, refused in (("満足を保証します", True), ("保証人が必要です", False), ("保証人なしでも保証します", True), ("保証書を送ります", True)):
            problems = postgate.check("x", text, {"platforms": {"x": {}}, "banned_patterns": [given.group(1)]})
            self.assertEqual(any(p.startswith("banned wording") for p in problems), refused, text)

    def test_console_blocks(self):
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            blocks = re.findall(r"```console\n(.*?)```", f.read(), re.S)
        self.assertTrue(blocks, "README has no console example")
        with tempfile.TemporaryDirectory() as d:
            work = os.path.join(d, "repo")
            shutil.copytree(ROOT, work, ignore=shutil.ignore_patterns(".git", "__pycache__", "build", "*.egg-info", "outbox"))
            for step in re.findall(r"^\$ (.*)\n((?:(?!\$ ).*\n)*)", "".join(blocks), re.M):
                command, want = step
                argv = shlex.split(command)
                self.assertEqual(argv[0], "python", command)
                p = subprocess.run([sys.executable, "-B"] + argv[1:], cwd=work, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
                pattern = ".*".join(re.escape(x) for x in want.strip().split("..."))
                self.assertRegex(p.stdout.strip(), re.compile(r"\A" + pattern + r"\Z", re.S), command)


if __name__ == "__main__":
    unittest.main()
