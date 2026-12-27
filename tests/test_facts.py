"""The facts line of the README is the one that tools/facts.py counts, the tool can say no, and two
sentences of the first screen are held: postgate.py imports nothing that reaches a network or starts a
program, and the pages hold no number of tests typed by hand."""
import ast, contextlib, io, os, re, sys, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import facts  # noqa: E402

# modules that read and write local files, text and the clock; nothing here opens a connection or runs a program
ALLOWED = {"__future__", "argparse", "datetime", "hashlib", "json", "os", "pathlib", "random", "re", "stat", "sys",
           "time", "unicodedata", "msvcrt", "fcntl"}
OS_NAMES = {"name", "linesep", "lseek", "fstat"}          # what postgate.py may use of os: no system, popen, exec or spawn


def run(*argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
        code = facts.main(list(argv))
    return code, out.getvalue()


class FactsLine(unittest.TestCase):
    def test_the_readme_holds_the_line_that_the_script_counts(self):
        code, out = run("--check")
        self.assertEqual(code, 0, out)
        with open(os.path.join(ROOT, "README.md"), encoding="utf-8") as f:
            self.assertIn("%s\n%s\n%s" % (facts.BEGIN, out.strip(), facts.END), f.read())

    def test_a_stale_number_is_refused(self):
        real = facts.read

        def stale(*path):
            text = real(*path)
            return re.sub(r"(checked by the tests: )\d+( tests)", r"\g<1>7\2", text) if path == ("README.md",) else text
        with mock.patch.object(facts, "read", stale):
            code, out = run("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("README.md states something else", out)

    def test_a_coverage_that_ci_did_not_measure_is_refused(self):
        stated = facts.stated_coverage(facts.read("README.md"))
        self.assertIsNotNone(stated, "the facts line states no coverage")
        self.assertEqual(run("--check", "--coverage", str(stated))[0], 0)
        code, out = run("--check", "--coverage", str(stated - 1))
        self.assertEqual(code, 1, out)
        self.assertIn("--write --coverage %d" % (stated - 1), out)

    def test_a_release_without_its_tag_or_a_test_file_that_does_not_load_is_no_fact(self):
        with mock.patch.object(facts.subprocess, "run", return_value=mock.Mock(stdout="v0.0.1\n", stderr="")):
            with self.assertRaisesRegex(ValueError, "git has no tag"):
                facts.release("## 9.9.9 - 2026-01-01\n")
            with self.assertRaisesRegex(ValueError, "does not load"):
                facts.count_tests()
        with mock.patch.object(facts.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(facts.release("## Unreleased\n## 9.9.9 - 2026-01-01\n"), ("9.9.9", "2026-01-01"))

    def test_the_matrix_is_read_as_systems_and_versions(self):
        self.assertEqual(facts.platforms('- {os: ubuntu-24.04, python: "3.9"}\n- {os: windows-latest, python: "3.12"}\n'
                                         '- {os: ubuntu-latest, python: "3.14"}'), "Linux (Python 3.9, 3.14) and Windows (Python 3.12)")
        with self.assertRaisesRegex(ValueError, "system name"):
            facts.platforms('- {os: plan9, python: "3.9"}')

    def test_no_other_page_states_a_number_of_tests(self):
        """Such a number was typed by hand in the README until 2026-12-27 and had to be corrected with every change."""
        for name in ("README.md", "CONTRIBUTING.md", "GUARANTEES.md", "FAIL-CLOSED.md", "HOW-THIS-IS-MADE.md", "SECURITY.md"):
            text = facts.read(name)
            place = facts.place(text)
            if place:
                text = text[:place.start()] + text[place.end():]
            self.assertIsNone(re.search(r"\b\d+ tests\b", text), name)


class FirstScreen(unittest.TestCase):
    def test_the_gate_imports_nothing_that_reaches_a_network_or_starts_a_program(self):
        tree = ast.parse(facts.read("postgate.py"))
        found, of_os = set(), set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found |= {a.name.split(".")[0] for a in node.names}
            elif isinstance(node, ast.ImportFrom):
                found.add((node.module or "").split(".")[0])
            elif isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "os":
                of_os.add(node.attr)
            elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
                self.assertNotIn(node.func.id, ("__import__", "exec", "eval"), "line %d" % node.lineno)
        self.assertEqual(found - ALLOWED, set())
        self.assertEqual(of_os - OS_NAMES, set())


if __name__ == "__main__":
    unittest.main()
