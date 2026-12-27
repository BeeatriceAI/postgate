"""The facts line of the README, counted from the repository so that it cannot go stale.
Standard library only.

    python tools/facts.py                  # print the line
    python tools/facts.py --check          # exit 1 if the README holds another line
    python tools/facts.py --write          # put the line into the README
    python tools/facts.py --check --coverage 98    # as CI does: the stated coverage must be the measured one

Where each fact comes from:
  tests      what the unittest loader finds in tests/ (the number "Ran N tests" prints)
  coverage   measured in CI only (the "coverage" job in .github/workflows/tests.yml); this script carries the
             number that the README states, and CI fails if its own measurement is another one
  platforms  the test matrix in .github/workflows/tests.yml
  release    the newest dated heading in CHANGELOG.md; if git and its tags are there, the tag must exist
  version    __version__ in postgate.py
  defects, promises, refused cases   rows of tests/defects.json, tests/guarantees.json and FAIL-CLOSED.md;
             other tests hold each of these lists to its document
"""
import argparse, json, os, re, subprocess, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
BEGIN = "<!-- facts: written by tools/facts.py, do not edit by hand -->"
END = "<!-- /facts -->"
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
    """(system, Python version, lowest allowed percentage) of the job that measures coverage."""
    job = need(re.search(r"^  coverage:\n(.*?)(?=^  \w|\Z)", workflow, re.S | re.M), "the coverage job").group(1)
    image = need(re.search(r"runs-on: ([\w.-]+)", job), "the system of the coverage job").group(1)
    python = need(re.search(r'python-version: "([\d.]+)"', job), "the Python of the coverage job").group(1)
    floor = need(re.search(r"--fail-under=(\d+)", job), "the lowest allowed coverage").group(1)
    return system(image), python, int(floor)


def release(changelog):
    version, date = need(re.search(r"^## (\d+\.\d+\.\d+) - (\d{4}-\d\d-\d\d)", changelog, re.M), "a dated release in CHANGELOG.md").groups()
    try:
        tags = subprocess.run(["git", "tag", "--list"], cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=30).stdout.split()
    except (OSError, subprocess.TimeoutExpired):
        tags = []                                # a download without git: the heading is all there is
    if tags and "v" + version not in tags:
        raise ValueError("facts: CHANGELOG.md names release %s, but git has no tag v%s" % (version, version))
    return version, date


def stated_coverage(readme):
    found = re.search(re.escape(BEGIN) + r".*?CI measures (\d+)% line and branch coverage.*?" + re.escape(END), readme, re.S)
    return int(found.group(1)) if found else None


def line(coverage=None):
    workflow, readme, project = read(".github", "workflows", "tests.yml"), read("README.md"), read("pyproject.toml")
    where, python, floor = coverage_job(workflow)
    if coverage is None:
        coverage = stated_coverage(readme)
    version, date = release(read("CHANGELOG.md"))
    now = need(re.search(r'^__version__ = "([^"]+)"', read("postgate.py"), re.M), "__version__").group(1)
    oldest = need(re.search(r'^requires-python = ">=([\d.]+)"', project, re.M), "requires-python").group(1)
    if re.search(r"^dependencies\s*=", project, re.M):
        raise ValueError("facts: pyproject.toml lists dependencies, and the line says there are none")
    refused = len(need(re.findall(r"^\| .* \| [12] \|$", read("FAIL-CLOSED.md"), re.M), "the rows of FAIL-CLOSED.md"))
    measured = "CI has not measured coverage yet" if coverage is None else (
        "CI measures %d%% line and branch coverage of `postgate.py` on %s with Python %s" % (coverage, where, python))
    return "; ".join([
        "**Facts**, written by `python tools/facts.py` and checked by the tests: %d tests" % count_tests(),
        "%s and fails under %d%%" % (measured, floor),
        "CI runs the tests on " + platforms(workflow),
        "last release %s on %s" % (version, date),
        "`main` is %s%s" % (now, "" if now == version else ", not released"),
        "%d defects listed, %d guarantees and %d refused cases, each held by a test"
        % (len(json.loads(read("tests", "defects.json"))), len(json.loads(read("tests", "guarantees.json"))), refused),
        "no dependencies, Python %s or newer" % oldest,
    ])


def place(readme):
    """The part of the README between the two marks, marks included; None if they are not there."""
    return re.search(re.escape(BEGIN) + r"(.*?)" + re.escape(END), readme, re.S)


def main(argv=None):
    ap = argparse.ArgumentParser(description="Count the facts line of the README from the repository.")
    ap.add_argument("--check", action="store_true", help="exit 1 if the README holds another line")
    ap.add_argument("--write", action="store_true", help="put the line into the README")
    ap.add_argument("--coverage", type=int, help="the percentage that was just measured; without it the stated one is carried")
    ns = ap.parse_args(argv)
    try:
        want = line(ns.coverage)
    except ValueError as e:
        print(e, file=sys.stderr)
        return 1
    readme = read("README.md")
    found = place(readme)
    have = found.group(1).strip() if found else None
    if ns.write:
        if not found:
            print("facts: README.md has no place for the line; put these two lines where it belongs:\n%s\n%s" % (BEGIN, END), file=sys.stderr)
            return 1
        with open(os.path.join(ROOT, "README.md"), "w", encoding="utf-8", newline="\n") as f:
            f.write(readme[:found.start()] + "%s\n%s\n%s" % (BEGIN, want, END) + readme[found.end():])
    print(want)
    if ns.check and have != want:
        print("facts: README.md states something else. Run: python tools/facts.py --write%s\n  README: %s"
              % (" --coverage %d" % ns.coverage if ns.coverage is not None else "", have), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
