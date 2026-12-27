"""The facts in the README are the ones that tools/facts.py counts, the tool can say no, and two
sentences of the first screen are held: postgate.py opens no connection and starts no program, and the
pages hold no number of tests typed by hand."""
import ast, contextlib, io, os, re, subprocess, sys, tempfile, unittest
from unittest import mock
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
EX = os.path.join(ROOT, "examples")
sys.path.insert(0, os.path.join(ROOT, "tools"))
import facts  # noqa: E402

# what postgate.py may import. Of these only os and sys lead to more, so their names are checked one by one
ALLOWED = {"__future__", "argparse", "datetime", "hashlib", "json", "os", "pathlib", "random", "re", "stat", "sys",
           "time", "unicodedata", "msvcrt", "fcntl"}
OS_NAMES = {"name", "linesep", "lseek", "fstat"}          # no system, popen, exec, spawn or startfile
SYS_NAMES = {"stdout", "stderr", "exit"}                  # no modules, which leads to every module


def not_allowed(source):
    """What the source names that could open a connection or start a program: imports, and names of os and sys."""
    found = set()
    tree = ast.parse(source)
    whole = {"os": OS_NAMES, "sys": SYS_NAMES}
    inside = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Attribute)}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found |= {"import " + a.name for a in node.names if a.name not in ALLOWED or a.asname and a.name in whole}
        elif isinstance(node, ast.ImportFrom):
            if node.module != "__future__":                       # "from os import popen" would hide the name
                found.add("from %s import" % node.module)
        elif isinstance(node, ast.Attribute):
            if isinstance(node.value, ast.Name) and node.attr not in whole.get(node.value.id, {node.attr}):
                found.add("%s.%s" % (node.value.id, node.attr))
            elif node.attr in whole:
                found.add("." + node.attr)                        # pathlib.os is os again
        elif isinstance(node, ast.Name):
            if node.id in whole and id(node) not in inside or node.id in ("__import__", "exec", "eval", "globals", "vars"):
                found.add(node.id)                                # getattr(os, "popen"), run = os
    return found


# Python itself reports these to an audit hook, whatever way the code takes to get there
WATCH = """import runpy, sys
def hook(event, args):
    if event.split(".")[0] in ("socket", "subprocess", "winreg") or event in (
            "os.system", "os.exec", "os.posix_spawn", "os.spawn", "os.fork", "os.forkpty", "os.startfile", "_winapi.CreateProcess"):
        print("REACHED OUT:", event, flush=True)
sys.addaudithook(hook)
sys.argv = sys.argv[1:]
runpy.run_path(sys.argv[0], run_name="__main__")
"""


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
            return re.sub(r"(\n- Tests: )\d+", r"\g<1>7", text) if path == ("README.md",) else text
        with mock.patch.object(facts, "read", stale):
            code, out = run("--check")
        self.assertEqual(code, 1, out)
        self.assertIn("README.md states something else", out)

    def test_a_coverage_that_ci_did_not_measure_is_refused(self):
        stated = facts.stated_coverage(facts.read("README.md"))
        self.assertIsNotNone(stated, "the facts state no coverage")
        self.assertEqual(run("--check", "--coverage", stated)[0], 0)
        with mock.patch.object(facts, "measure", return_value="12.3"):
            code, out = run("--check", "--measure")
        self.assertEqual(code, 1, out)
        self.assertIn("--write --coverage 12.3", out)

    def test_a_coverage_run_that_fails_or_is_under_the_floor_is_no_fact(self):
        self.assertRegex(facts.read(".coveragerc"), r"(?m)^fail_under = 97$")
        with mock.patch.object(facts.subprocess, "run", return_value=mock.Mock(returncode=2, stdout="")):
            with self.assertRaisesRegex(ValueError, "coverage"):
                facts.measure()

    def test_a_test_file_that_does_not_load_is_no_fact_and_git_is_not_needed(self):
        with mock.patch.object(facts.subprocess, "run", return_value=mock.Mock(stdout="v0.0.1\n", stderr="")):
            with self.assertRaisesRegex(ValueError, "does not load"):
                facts.count_tests()
        with mock.patch.object(facts.subprocess, "run", side_effect=OSError("no git")):
            self.assertEqual(facts.release("## Unreleased\n## 9.9.9 - 2026-01-01\n"), ("9.9.9", "2026-01-01"))

    def test_a_release_needs_its_tag_but_not_in_a_repository_around_the_folder(self):
        """A downloaded archive that is unpacked inside some other repository: git answers for that one."""
        with tempfile.TemporaryDirectory() as d:
            env = {k: v for k, v in os.environ.items() if not k.startswith("GIT_")}
            for args in (["init", "-q"], ["-c", "user.name=x", "-c", "user.email=1+x@users.noreply.github.com", "commit", "-q", "--allow-empty", "-m", "x"],
                         ["tag", "v0.0.1"]):
                subprocess.run(["git", "-C", d] + args, check=True, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            inside = os.path.join(d, "postgate-main")
            os.mkdir(inside)
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(facts, "ROOT", inside):
                self.assertEqual(facts.release("## 9.9.9 - 2026-01-01\n"), ("9.9.9", "2026-01-01"))
            with mock.patch.dict(os.environ, env, clear=True), mock.patch.object(facts, "ROOT", d):
                with self.assertRaisesRegex(ValueError, "git has no tag"):
                    facts.release("## 9.9.9 - 2026-01-01\n")
                with self.assertRaisesRegex(ValueError, "git has no tag"):
                    facts.release("## 9.9.9 - 2026-01-01\n", "9.9.10.dev0")
                self.assertEqual(facts.release("## 9.9.9 - 2026-01-01\n", "9.9.9")[0], "9.9.9")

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

    def test_nothing_to_install_and_the_oldest_python(self):
        project, readme = facts.read("pyproject.toml"), facts.read("README.md")
        self.assertNotRegex(project, r"(?m)^dependencies\s*=")
        oldest = re.search(r'(?m)^requires-python = ">=([\d.]+)"', project).group(1)
        self.assertEqual(set(re.findall(r"Python ([\d.]+\d) or newer", readme)), {oldest})


class FirstScreen(unittest.TestCase):
    def test_the_gate_names_nothing_that_reaches_a_network_or_starts_a_program(self):
        self.assertEqual(not_allowed(facts.read("postgate.py")), set())

    def test_the_check_above_sees_the_ways_around_it(self):
        """A second session found on 2026-12-27 that "from os import popen" went through."""
        for line in ("from os import popen", "import os as o", "import socket", "import urllib.request", "run = os", "os.system('x')",
                     "getattr(os, 'popen')", "sys.modules['os']", "pathlib.os.popen('x')", "__import__('socket')"):
            self.assertTrue(not_allowed(line), line)

    def watched(self, source, *args):
        with tempfile.TemporaryDirectory() as d:
            gate = os.path.join(d, "postgate.py")
            with open(gate, "w", encoding="utf-8", newline="\n") as f:
                f.write(source)
            p = subprocess.run([sys.executable, "-B", "-c", WATCH, gate, "--rules", os.path.join(EX, "rules.example.json"), "--platform", "x",
                                "--receipts", os.path.join(d, "r.jsonl"), "--approvals", os.path.join(EX, "approvals.example.jsonl")] + list(args),
                               stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=60)
        return p.returncode, p.stdout

    def test_a_run_opens_no_connection_and_starts_no_program(self):
        """Seen from outside the code: Python reports each such call to an audit hook."""
        source = facts.read("postgate.py")
        for name, code in (("caption_pass.txt", 0), ("caption_fail.txt", 1), ("missing.txt", 2)):
            rc, out = self.watched(source, "--caption", os.path.join(EX, name))
            self.assertEqual(rc, code, out)
            self.assertNotIn("REACHED OUT", out)
        for line in ("import os; os.popen('echo x').close()", "import os; os.system('exit 0')", "import socket; socket.socket().close()"):
            out = self.watched(source.replace("def _run(argv) -> int:\n", "def _run(argv) -> int:\n    %s\n" % line),
                               "--caption", os.path.join(EX, "caption_pass.txt"))[1]
            self.assertIn("REACHED OUT", out, line)               # else the runs above would show nothing


if __name__ == "__main__":
    unittest.main()
