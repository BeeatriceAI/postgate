"""The facts in the README, counted from the repository so that they cannot go stale.
Standard library only.

    python tools/facts.py                      # print them
    python tools/facts.py --check              # exit 1 if the README states something else
    python tools/facts.py --write              # put them into the README
    python tools/facts.py --check --measure    # as CI does on Linux: measure the coverage too, and compare it
                                               # (needs: python -m pip install coverage==7.18.0)

Where each fact comes from:
  tests      what the unittest loader finds in tests/ (the number "Ran N tests" prints)
  coverage   measured with --measure, in the "coverage" job of .github/workflows/tests.yml. WITHOUT --measure this
             script only repeats the number that the README states and cannot say whether it is right.
             Windows runs other lines than Linux (the file lock) and gives another number
  platforms  the test matrix in .github/workflows/tests.yml
  release    the newest dated heading in CHANGELOG.md; if git and its tags are there, the tag must exist,
             except while postgate.py carries that very version (the release is being prepared)
  version    __version__ in postgate.py
  defects, promises, refused cases   rows of tests/defects.json, tests/guarantees.json and FAIL-CLOSED.md;
             other tests hold each of these lists to its document
Only --measure needs anything outside the standard library.
"""
import argparse, json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BEGIN = "<!-- facts: written by tools/facts.py, do not edit by hand -->"
END = "<!-- /facts -->"
COVERED = ["test_postgate", "test_regressions", "test_readme", "test_dry_run_publisher", "test_failclosed"]
SYSTEMS = (("ubuntu", "Linux"), ("windows", "Windows"), ("macos", "macOS"))


def read(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def need(found, what):
    if not found:
        raise ValueError("facts: cannot find " + what)
    return found


def system(image):
    return need([name for start, name in SYSTEMS if image.startswith(start)], "a system name for " + image)[0]


def count_tests():
    code = ("import unittest; loader = unittest.TestLoader(); suite = loader.discover('tests'); "
            "print(suite.countTestCases(), len(loader.errors))")
    p = subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=120)
    found = re.fullmatch(r"(\d+) 0\s*", p.stdout)
    return int(need(found, "the tests (a test file does not load): " + (p.stdout + p.stderr)[-300:]).group(1))


def platforms(workflow):
    rows = need(re.findall(r'\{os: ([\w.-]+), python: "([\d.]+)"\}', workflow), "the test matrix")
    by_system = {}
    for image, python in rows:
        by_system.setdefault(system(image), []).append(python)
    return " and ".join("%s (Python %s)" % (name, ", ".join(pythons)) for name, pythons in by_system.items())


def coverage_job(workflow):
    """(system, Python version) of the job that measures coverage."""
    job = need(re.search(r"^  coverage:\n(.*?)(?=^  \w|\Z)", workflow, re.S | re.M), "the coverage job").group(1)
    image = need(re.search(r"runs-on: ([\w.-]+)", job), "the system of the coverage job").group(1)
    python = need(re.search(r'python-version: "([\d.]+)"', job), "the Python of the coverage job").group(1)
    need("tools/facts.py --check --measure" in job, "the step that measures and compares")
    return system(image), python


def measure():
    """Line and branch coverage of postgate.py in percent, as text. coverage itself fails under the floor in .coveragerc."""
    env = dict(os.environ, PYTHONPATH="tests")
    total = ""
    for args in (["erase"], ["run", "-m", "unittest"] + COVERED, ["combine"], ["report"], ["report", "--format=total"]):
        last = args[-1] == "--format=total"
        p = subprocess.run([sys.executable, "-B", "-m", "coverage"] + args, cwd=ROOT, env=env, text=True, stdout=subprocess.PIPE if last else None)
        if p.returncode:
            raise ValueError("facts: 'coverage %s' ended with %d (not installed? python -m pip install coverage==7.18.0)" % (args[0], p.returncode))
        total = p.stdout
    return total.strip()


def release(changelog, now=None):
    version, date = need(re.search(r"^## (\d+\.\d+\.\d+) - (\d{4}-\d\d-\d\d)", changelog, re.M), "a dated release in CHANGELOG.md").groups()
    def git(*args):
        return subprocess.run(("git",) + args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=30).stdout.strip()
    try:                                         # --show-prefix is empty only at the top of a repository
        tags = [] if git("rev-parse", "--show-prefix") else git("tag", "--list").split()
    except (OSError, subprocess.TimeoutExpired):
        tags = []                                # a download without git: the heading is all there is
    if tags and "v" + version not in tags and version != now:      # now: the release being prepared
        raise ValueError("facts: CHANGELOG.md names release %s, but git has no tag v%s" % (version, version))
    return version, date


def stated_coverage(readme):
    found = re.search(re.escape(BEGIN) + r".*?\n- Coverage: ([\d.]+)% of the lines and branches.*?" + re.escape(END), readme, re.S)
    return found.group(1) if found else None


def lines(coverage=None):
    workflow, readme = read(".github", "workflows", "tests.yml"), read("README.md")
    where, python = coverage_job(workflow)
    if coverage is None:
        coverage = need(stated_coverage(readme), "a coverage number in the README (give one with --coverage, or --measure it)")
    now = need(re.search(r'^__version__ = "([^"]+)"', read("postgate.py"), re.M), "__version__").group(1)
    version, date = release(read("CHANGELOG.md"), now)
    refused = len(need(re.findall(r"^\| .* \| [12] \|$", read("FAIL-CLOSED.md"), re.M), "the rows of FAIL-CLOSED.md"))
    return "\n".join([
        "**Facts**, counted by `python tools/facts.py`",
        "",
        "- Tests: %d. CI runs them on %s." % (count_tests(), platforms(workflow)),
        "- Coverage: %s%% of the lines and branches of `postgate.py`, measured by CI on %s with Python %s." % (coverage, where, python),
        "- Last release: %s on %s. %s" % (version, date, "" if now == version else "`main` is %s, not released." % now),
        "- Lists with a test for every row: %d defects, %d guarantees, %d refused cases."
        % (len(json.loads(read("tests", "defects.json"))), len(json.loads(read("tests", "guarantees.json"))), refused),
    ]).replace(" \n", "\n")


def place(readme):
    """The part of the README between the two marks, marks included; None if they are not there."""
    return re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), readme, re.S)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Count the facts in the README from the repository.")
    ap.add_argument("--check", action="store_true", help="exit 1 if the README states something else")
    ap.add_argument("--write", action="store_true", help="put them into the README")
    ap.add_argument("--coverage", help="the percentage that CI measured, if you cannot measure it on Linux yourself")
    ap.add_argument("--measure", action="store_true", help="measure the coverage here; without it the stated number is only repeated")
    ns = ap.parse_args(argv)
    try:
        if ns.measure:
            ns.coverage = measure()
        want = lines(ns.coverage)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    readme = read("README.md")
    found = place(readme)
    have = found.group(1).strip() if found else None
    if ns.write:
        if not found:
            print("facts: README.md has no place for the facts; put these two lines where they belong:\n%s\n%s" % (BEGIN, END), file=sys.stderr)
            return 1
        with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(readme[:found.start()] + "%s\n%s\n%s" % (BEGIN, want, END) + readme[found.end():])
    print(want)
    if ns.check and have != want:
        print("facts: README.md states something else. Run: python tools/facts.py --write%s\n  README: %s"
              % (" --coverage %s" % ns.coverage if ns.coverage is not None else "", have), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
