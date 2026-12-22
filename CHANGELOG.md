# Changelog

## 0.2.0 - 2026-12-22 (first tagged release)
Every item under "Fixed" could let through a caption that should have been stopped.
- Fixed: an approval did not cover the first comment. A first comment now needs `first_comment_sha` in the approval row.
- Fixed: an early `APPROVE` won over a later `REJECT` of the same text. The last matching row now wins.
- Fixed: a misspelt or wrongly typed setting in the rules file was ignored. It is now an error (exit 2).
- Fixed: a receipt that could not be written was ignored. It is now an error (exit 2).
- Fixed: banned wording got through with an invisible character, a line break or full-width letters inside it.
- Fixed: hashtags with accents, in other scripts, or one letter long were not counted; `#install` inside a link was.
- Fixed: a keyword matched inside another word ("ai" in "said").
- Fixed: a byte order mark, as some Windows editors add, counted as text and changed the approval sha.
- Changed: unreadable input gives exit code 2 and one line, not a traceback. Number-only tags such as `#1` do not count as hashtags.
- Added: `postgate` command (pyproject.toml), CI on Linux, Windows and macOS, tests that run the README commands, SECURITY.md, CONTRIBUTING.md, issue templates.

## 0.1.0 - 2026-12-18 (never tagged)
- First public packaging of code that ran in a private home lab. Rewritten to remove internal paths, names and dependencies; tests added.
