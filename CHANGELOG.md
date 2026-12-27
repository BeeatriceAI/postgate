# Changelog

## Unreleased (0.3.0.dev0)
- **Fixed:** gates that ran at the same time with one `--receipts` file could write over each other on Windows: a gate said `GATE PASS`, and its receipt was gone. In our test, four processes lost 195 to 211 of 600 receipts. A gate now locks the receipts file while it writes; no extra file is made, and other programs can read it meanwhile. What you can notice: a gate waits up to 10 seconds for its turn and then ends with exit 2, and on a drive that does not support file locks `--receipts` now ends with exit 2. Update every copy of postgate that writes to the same file: 0.2.0 and older do not take the lock. If you already run the gate inside `flock` on the receipts file itself (Linux), the gate now waits 10 seconds for that lock and ends with exit 2: drop the `flock`, or use another file for it.
- **Fixed, may need action:** a banned phrase got through if the caption had a curly apostrophe or quote where the pattern has a straight one, another dash or hyphen where the pattern has `-`, or a control character inside; also if the pattern was written with a curly apostrophe or with accents as separate characters. These are found now, so a caption that passed can fail. A pattern with letters or digits and a `-` now also finds the long dash in that place (`must-have` refuses `must—have`). A pattern without letters or digits (`"`, `\s-\s`) is judged as before, and so is a pattern against a dash itself. Nothing that was refused passes now. Two ways this can refuse too much: joining an accent to its letter changes a pattern in which the separate accent is optional (`pate`, a separate accent and `?` meant "pate, with or without the accent" and now also finds `pat`), so write such a pattern as `pat(e|é)`; and in a pattern about a sign, the letter of a flag or the digits of a code count as letters or digits (`(?i)'`, `\x27`), so it now also finds the curly sign.
- **Fixed, may need action:** a key that is there twice in one JSON object of the rules or approvals file (a second `banned_patterns`, the same platform again) silently replaced the first one, so a limit, a banned phrase or a `REJECT` was lost. It is now an error (exit 2) that names the file, the key and, for approvals, the line. One old row like that in the approvals file stops every check that reads the file, as broken JSON does. Two platforms that differ only in letter case (`X` and `x`) are refused too: the gate only ever read the one in small letters. Keys that start with `_` are notes: they may repeat, and so may keys inside them.
- **Fixed, may need action:** a later `REJECT` was skipped without a word unless its platform and hashes were written exactly like those of the `APPROVE`, and the gate passed. A `REJECT` (or any other verdict that is not `APPROVE`) now cancels if nothing in it points to another post: a key may be left out, letter case does not count, and a shortened hash is enough. What an `APPROVE` must name has not changed. Two things you can notice. A caption that passed can now fail with exit 1. And a row with such a verdict now ends the check with exit 2 if it cannot be understood: it names no text, its hash is not 8 to 64 hexadecimal digits, or its platform is not text or is not in the rules file (`all`, `*`, `x, linkedin`, a typo). A row for an unknown platform stops the checks of every caption, not only of the one it names, so if several rules files share one approvals file, give each its own or list all platforms in each. To reject a text for all platforms, leave the platform out. A row without a verdict is taken for a note and causes exit 2 only if it names this very text and an unknown platform.
- Added: FAIL-CLOSED.md with its test, and line and branch coverage in CI.
- Fixed: after a run that was stopped while writing its receipt, the next receipt was appended to the cut-off line, so it could not be read. It now starts on a new line. The cut-off line stays as it is.
- **Fixed, may need action:** an empty `--approvals` (for example from a shell variable that was not set) let a caption pass without any approval. An empty `--approvals`, `--first-comment` or `--receipts` now ends with exit 2. A script that passed an empty value on purpose must leave the option out.
- Added: GUARANTEES.md, a table of what the gate promises and the test for each promise, checked by `tests/test_guarantees.py`.
- Fixed: emoji, dashes and other symbols counted as plain words on line 1. A caption that passed only because of them now fails.
- Fixed: a bare domain was not weighted as a link. With `url_weight` set, the length of a caption with a bare domain can change (a short domain now counts longer). Only the endings listed in the README are recognised. A hashtag that looks like a domain (`#open.ai`) is still a hashtag.
- Fixed: markdown marks inside a banned phrase (`click the **link**`) got through. A banned pattern now also matches text with `* _ ~` and backticks removed.
- Changed: the version is `0.3.0.dev0`, so a receipt from these rules cannot be read as one from 0.2.0.
- Added: receipt rows carry `utc`, `rules_sha` and `version`. A reader that rejects unknown keys must allow these three.
- Changed: private vulnerability reporting is switched on for this repository, and SECURITY.md links to the report form.
- Fixed: the commit e-mail check in CI looked only at tags for a pull request, because there is no local branch; it now checks HEAD too.
- Added: DEFECTS.md, and `tools/revert_check.py`, which undoes each listed fix and checks that its regression test then fails.
- Added: `examples/dry_run_publisher.py`, a publisher that writes to a local folder only after a clear pass, with tests.
- Fixed: on Linux the pre-push hook never ran after the `cp` in the README, because the file was not marked as executable; git ignored it and pushed. If you installed it before, copy it again.
- Changed: the hook refuses the push when it finds no Python. Before, it said so and let the push through. `git push --no-verify` skips the hook.
- Fixed: a banned pattern with `\b` missed a phrase inside a line of Japanese, Chinese, Thai, Lao, Khmer or Burmese. It is found now, also inside a longer word, so a caption that passed can fail. Texts without letters of these scripts are judged as before.
- Fixed: the pre-push hook refused every push if `python3` was only a placeholder that prints a hint, as Windows can have. It now takes the first of `python3` and `python` that really runs Python code. Copy the hook again to get this.
- Fixed: if somebody else had pushed first, the hook stopped with `bad object`. It now checks the whole history, and, without `--force`, git then says to fetch.
- Fixed: the hook did not look at the tagger address of an annotated tag that is pushed, only at commits. A tag with another address is refused now. Pull to get this: the installed hook uses the check in your current branch, so an older branch still has the old one. Tags that you pushed before were not checked by the hook; run `python tools/commit_email_check.py .` to check every tag in your clone.
- Added: the README shows how to let one longer word pass a `\b` pattern in scripts without spaces.
- Changed: for a tag with a disallowed address, `commit_email_check` says to make the tag again. Before, it said to rewrite commits.
- Added: two limits of the commit e-mail check are now written down (`mergetag`, `--force`).

## 0.2.0 - 2026-12-22 (first tagged release)
Every item under "Fixed" could let through a caption that should have been stopped.
- **Changed, needs action:** approvals now hold the full sha256. The 12-character form of 0.1.0 could be collided: two different captions with the same short id were found in under a minute. An old short approval is refused and the message says so.
- Fixed: an approval did not cover the first comment. A first comment now needs `first_comment_sha` in the approval row.
- Fixed: an early `APPROVE` won over a later `REJECT` of the same text. The last matching row now wins.
- Fixed: a misspelt or wrongly typed setting in the rules file was ignored. It is now an error (exit 2).
- Fixed: a receipt that could not be written was ignored. It is now an error (exit 2).
- Fixed: banned wording got through with an invisible character (also variation selectors and blank-looking letters), a line break or full-width letters inside it.
- Fixed: hashtags with accents, in other scripts, or one letter long were not counted; `#install` inside a link was.
- Fixed: a keyword matched inside another word ("ai" in "said").
- Fixed: a byte order mark, as some Windows editors add, counted as text and changed the approval sha.
- Changed: unreadable input gives exit code 2 and one line, not a traceback. Number-only tags such as `#1` do not count as hashtags.
- Added: `postgate` command (pyproject.toml), CI on Linux and Windows, tests that run the README commands, SECURITY.md, CONTRIBUTING.md, issue templates.

## 0.1.0 - 2026-12-18 (never tagged)
- First public packaging of code that ran in a private home lab. Rewritten to remove internal paths, names and dependencies; tests added.
