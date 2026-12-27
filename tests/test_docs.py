"""The pages that a reader has to take on trust, held to what can be checked: CORRECTIONS.md is the list in
corrections.json and fits the git history, and every link between the pages leads to a file or a heading."""
import glob, json, os, re, subprocess, unittest
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
PAGES = sorted(glob.glob(os.path.join(ROOT, "*.md")))
HOW = ("words removed", "code fixed")


def text(*path):
    with open(os.path.join(ROOT, *path), encoding="utf-8") as f:
        return f.read()


def git(*args):
    p = subprocess.run(("git",) + args, cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    return p.stdout.decode("utf-8", "replace") if p.returncode == 0 else None


def corrections():
    return json.loads(text("tests", "corrections.json"))


def anchors(page):
    """The names GitHub gives the headings of a page."""
    heads = re.findall(r"^#+ (.+)$", re.sub(r"```.*?```", "", page, flags=re.S), re.M)
    return {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in heads}


class Docs(unittest.TestCase):
    def test_the_corrections_page_is_the_list_that_is_checked(self):
        lines = [x for x in text("CORRECTIONS.md").splitlines() if x.startswith("| ") and not x.startswith(("| Id", "|---"))]
        self.assertEqual(lines, ['| %s | "%s" | `%s` | %s (`%s`) | %s (`%s`, %s) | %s |' % (
            r["id"], r["said"], r["file"], r["from"], r["first"], r["until"], r["end"], r["how"], r["true"]) for r in corrections()])

    def test_a_removed_statement_is_not_said_today_and_a_fixed_one_names_its_defect(self):
        rows = corrections()
        self.assertTrue(rows)
        fixes = {d["id"]: d["commit"] for d in json.loads(text("tests", "defects.json"))}
        for r in rows:
            self.assertIn(r["how"], HOW, r["id"])
            if r["how"] == "words removed":
                self.assertNotIn(r["said"], text(r["file"]), r["id"])
                self.assertEqual(r["defects"], [], r["id"])
            else:
                self.assertTrue(r["defects"], r["id"])
                self.assertIn(r["end"], [fixes.get(d) for d in r["defects"]], r["id"])
                for d in r["defects"]:
                    self.assertIn(d, fixes, r["id"])

    def test_the_corrections_fit_the_git_history(self):
        """The words were in the file at the first commit and just before the last one; removed words are gone at the last one."""
        if any(git("rev-parse", "--verify", "--quiet", r[k] + "^{commit}") is None for r in corrections() for k in ("first", "end")):
            self.skipTest("the git history is not here (a downloaded archive, or a shallow clone)")
        for r in corrections():
            at = lambda commit: (git("show", "%s:%s" % (commit, r["file"])) or "").replace("\r\n", "\n")
            self.assertIn(r["said"], at(r["first"]), r["id"])
            self.assertNotIn(r["said"], at(r["first"] + "^"), r["id"])
            self.assertIn(r["said"], at(r["end"] + "^"), r["id"])
            if r["how"] == "words removed":
                self.assertNotIn(r["said"], at(r["end"]), r["id"])
            for commit, day in ((r["first"], r["from"]), (r["end"], r["until"])):
                self.assertEqual(git("show", "-s", "--format=%cs", commit).strip(), day, r["id"])

    def test_every_link_between_the_pages_leads_to_a_file_or_a_heading(self):
        for page in PAGES:
            with open(page, encoding="utf-8") as f:
                body = f.read()
            for link, anchor in re.findall(r"\]\(([^)#\s]*)(?:#([^)\s]*))?\)", body):
                if re.match(r"[a-z]+:", link):
                    continue
                target = os.path.join(os.path.dirname(page), link) if link else page
                self.assertTrue(os.path.exists(target), "%s -> %s" % (os.path.basename(page), link))
                if anchor and target.endswith(".md"):
                    with open(target, encoding="utf-8") as f:
                        self.assertIn(anchor, anchors(f.read()), "%s -> %s#%s" % (os.path.basename(page), link, anchor))

    def test_a_place_that_a_page_names_in_words_exists(self):
        """CONTRIBUTING.md sent the reader to "Corrections" in DEFECTS.md, and there was no such heading."""
        named = [(page, place, name) for page in PAGES for place, name in re.findall(r'under "([^"]+)" in \[?([\w-]+\.md)', text(page))]
        for page, place, name in named:
            self.assertIn(place, re.findall(r"(?m)^#+ (.+)$", text(name)), "%s -> %s" % (os.path.basename(page), name))

    def test_the_way_to_report_a_wrong_sentence_names_the_list(self):
        rule = [x for x in text("CONTRIBUTING.md").splitlines() if "turns out to be wrong" in x]
        self.assertEqual(len(rule), 1)
        self.assertIn("CORRECTIONS.md", rule[0])
        self.assertIn("tests/corrections.json", rule[0])


if __name__ == "__main__":
    unittest.main()
