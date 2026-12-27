# postgate

[![tests](https://github.com/BeeatriceAI/postgate/actions/workflows/tests.yml/badge.svg)](https://github.com/BeeatriceAI/postgate/actions/workflows/tests.yml)
[![licence](https://img.shields.io/github/license/BeeatriceAI/postgate)](LICENSE)

**What it is:** a command line program in one Python file. It reads the caption of a social media post from a file and checks it against rules that you wrote in a JSON file. Only exit code 0 is a pass.

**Who it is for:** people whose posts are published by a script or by an AI agent, and who want that script to stop when a caption breaks a rule.

**What it does not do:** it never posts anything, and it makes no network request. It does not judge whether a caption is true, kind, or allowed by a platform, and it cannot tell who wrote an approval.

<!-- facts: written by tools/facts.py, do not edit by hand -->
**Facts**, counted by `python tools/facts.py`

- Tests: 136. CI runs them on Linux (Python 3.9, 3.12, 3.14) and Windows (Python 3.12).
- Coverage: 97.5% of the lines and branches of `postgate.py`, measured by CI on Linux with Python 3.14.
- Last release: 0.3.0 on 2026-12-27.
- Lists with a test for every row: 33 defects, 12 guarantees, 26 refused cases.
<!-- /facts -->

## Try it: two commands, nothing to install

You need git and Python 3.9 or newer. Nothing is installed.

```
git clone https://github.com/BeeatriceAI/postgate
cd postgate
```

```console
$ python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_pass.txt
GATE PASS 8cd8caef3fd8  caption sha 5662ef6a86bfaa55894fb369692978e2471cac9e31d66709b00c93f6d4b673a5
$ python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_fail.txt
GATE FAIL 9a45c472254c
 - duplicate hashtags
 - line 1 must state the subject in 4+ plain words before tags
 - banned wording: \bclick the link\b
 - x: uses 0 keyword phrases, need 1
```

The first command ends with exit code 0, the second with 1. `tests/test_readme.py` runs every `console` block on this page and compares the output. If your system has no `python` command, use `python3`, or `py` on Windows.

## What it does not do, and what was never tested

- It never posts and never contacts a platform. A program that ignores the exit code is not stopped by it.
- It checks the form of a text. It does not check truth, tone, platform policy, AI-disclosure labels, link previews or media.
- It cannot tell that an approval came from a real reviewer. It only checks that the approvals file names this exact text.
- It does not count length the way a platform does. The limits in `examples/rules.example.json` are examples, and platforms change theirs.
- A banned phrase written with look-alike letters from another alphabet gets through. So does one written without its apostrophe or hyphen.
- A receipt says what was checked and with which rules file. It is not signed and can be edited.

Never tested:

- macOS, for anything newer than release 0.2.0. All tests of 0.2.0 passed there on 2026-12-22 (run 51097900982, second attempt). The job was then removed (commit `ceb665f`), because 4 of its 6 attempts got no machine from GitHub.
- The lock on the receipts file on a network drive.
- Its length count against what a platform counts or accepts.
- Japanese, Chinese, Thai, Lao, Khmer and Burmese text by somebody who reads the language. We tried a few made-up sentences in each.
- Speed, and very large captions or rules files.
- Use in front of real posts. As of 2026-12-27, we know of nobody who runs postgate in front of real posts. We do not run it in front of our own posts yet. So no real post has been stopped by it, and the only refused captions on record are the ones in the test suite. Every defect in DEFECTS.md was found by our own reviews and tests, and none came from a user.

Each check has more limits: see [Limits of each check](#limits-of-each-check).

## Why

Captions get edited at the last minute. A link pushes the text over the limit, tags go missing on one platform, a banned phrase comes back, or the text that was approved is not the text that is posted. A written checklist does not stop a script, but a command with an exit code does, if the script obeys the exit code.

## What it checks

- Per platform: max length (optional URL weight, as X counts links as a fixed length; with a weight set, a bare domain ending in `.com .net .org .io .ai .co .app .dev .me .uk` counts as a link too), hashtag count range, duplicates, hashtags in a first comment (Instagram style).
- Line 1 must state the subject in N plain words before any tag. A word needs at least one letter or digit, so emoji (keycaps included) and dashes do not count.
- Banned patterns (regex) over caption plus first comment, also with invisible characters removed, blank-looking letters read as spaces or removed, full-width letters folded, line breaks read as spaces, control characters removed, curly quotes made straight, every dash read as `-`, and the markdown marks `* _ ~` and backtick removed. `\b` in a pattern also counts as true next to a Thai, Lao, Burmese, Khmer, Japanese or Chinese letter, because these scripts have no spaces between words.
- Keyword coverage, whole words only: at least N phrases from your list, with simple inflection tolerance (`built in public` matches `build in public`).
- Optional approval binding: an approvals JSONL names `platform`, `caption_sha` (the full sha256 of the caption, as the gate prints it) and `verdict: APPROVE`. A first comment needs its own `first_comment_sha` in the same row. Any edit voids the approval, except white space added or removed at the two ends. A shortened sha, as version 0.1.0 used it, is refused with a message. The last matching row wins, so a later `REJECT` cancels an `APPROVE`. A `REJECT` does not have to be exact: a key that is left out fits any post, letter case does not count, and a shortened sha is enough. One that names no text, or a platform that is not in the rules file (`all`, a typo), is an error (exit 2), not skipped; leave the platform out to reject a text everywhere.
- Optional receipts JSONL: id, platform, sha, time (UTC), `rules_sha` (sha256 of the rules file as read), version, pass, problems. If the receipt cannot be written, the gate does not pass. Gates may run at the same time with one receipts file: each waits for its turn, at most 10 seconds.
- A rules file with an unknown setting is refused, so a misspelt rule cannot be skipped without notice. So is a rules or approvals file with the same key twice in one object, because JSON would keep only the last. Keys that start with `_` are notes: they may repeat, and so may keys inside them.

## Install and use

Copy `postgate.py` into your project: one file, Python 3.9 or newer, no dependencies. Or install the command:

```
pip install --upgrade git+https://github.com/BeeatriceAI/postgate@v0.3.0
```

That installs release 0.3.0. **If you have 0.2.0, upgrade:** it can pass a caption that should have been stopped; [CHANGELOG.md](CHANGELOG.md) says how.

Put it in front of whatever posts for you:

```
postgate --rules rules.json --platform x --caption post.txt && your-post-command
```

In Windows PowerShell 5, which has no `&&`:

```
postgate --rules rules.json --platform x --caption post.txt; if ($LASTEXITCODE -eq 0) { your-post-command }
```

| Exit code | Meaning |
|---|---|
| 0 | every rule passed |
| 1 | at least one rule failed; every reason is printed |
| 2 | the check could not run: unreadable file, broken JSON, unknown or wrong setting in the rules, the same key twice, receipt could not be written |

### Approval bound to the exact text

`examples/approvals.example.jsonl` approves one caption. The approved one passes; a caption nobody approved does not:

```console
$ python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_pass.txt --approvals examples/approvals.example.jsonl
GATE PASS 8cd8caef3fd8  caption sha 5662ef6a86bfaa55894fb369692978e2471cac9e31d66709b00c93f6d4b673a5
$ python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_fail.txt --approvals examples/approvals.example.jsonl
GATE FAIL 9a45c472254c
... - no APPROVE for x caption sha ... (re-review after any edit)
```

### A publisher that obeys the gate

`examples/dry_run_publisher.py` runs the gate and writes the caption into a local folder only if the gate exited with 0, printed only `GATE PASS` for this text, and wrote no error. White space at the two ends does not count, as in the gate; a text that is already there is not written again. It contacts no platform.

```console
$ python examples/dry_run_publisher.py --rules examples/rules.example.json --platform x --caption examples/caption_pass.txt --outbox outbox
PUBLISHED (dry run): 1 file in outbox
$ python examples/dry_run_publisher.py --rules examples/rules.example.json --platform x --caption examples/caption_fail.txt --outbox outbox
NOT PUBLISHED: the gate ended with exit code 1
...
```

`tests/test_dry_run_publisher.py` checks that the folder stays empty when a rule fails, the approval is missing or for other text, the rules file is broken, the receipt cannot be written, or the gate crashes, is killed, hangs, cannot be started or prints something else. It handles no first comments, and it does not cover what a real platform adds, such as an answer that gets lost.

## Limits of each check

Length:

- The check is deliberately simple and errs by using raw length when no weight is set. X counts weighted characters, not simply code points.
- A bare domain with an ending outside the list under [What it checks](#what-it-checks) is counted by its typed length.
- With `url_weight` set, a link ends at the first character that is not plain ASCII. Plain ASCII text directly behind a link still counts as part of it. A link with accented or Cyrillic letters in its path counts longer than the weight, so a caption that a platform would take can be refused.

Hashtags:

- A `#fragment` after a bare domain (`a.com/#install`) still counts as a tag.
- For hashtags, a link that starts with `http` ends only at white space, so a tag written directly behind such a link is not counted.

Banned wording:

- Markdown links and other markup are not parsed; only the marks `* _ ~` and backtick are removed before the banned-wording check. Removing them can also reject text that was fine (`2*3` matches a pattern for `23`).
- In Thai, Lao, Burmese, Khmer, Japanese and Chinese nothing marks the end of a word, so `\bphrase\b` is also found inside a longer word (a pattern for 保証, "guarantee", refuses 保証人, "guarantor"). To let one such word pass, name it in the pattern: `\b保証(?!人)\b` still refuses 保証 and lets 保証人 pass. Other longer words stay refused until you name them too. Keywords and the word count of line 1 still need spaces or punctuation there.
- Korean endings are attached to the word: leave out the last `\b` to find them. In Hindi and other scripts with vowel signs, `\b` after such a sign does not match; leave it out there too.
- Write patterns with straight quotes and a plain `-`: they then also find curly quotes and other dashes in the text. In the pattern itself only a curly apostrophe between two letters is read as a straight one; a pattern with a long dash finds only the long dash. A pattern without letters or digits is about a sign, not a phrase, and sees the signs as they were written. Guillemets (`« »`) are not read as quotes, and a phrase written without its apostrophe or hyphen (`dont`, `must have`) needs its own pattern.
- Look-alike letters from other alphabets (a Cyrillic letter inside a Latin word) are not folded, so a banned phrase written that way gets through.
- On an output that cannot show a letter of a reason (Japanese on some Windows consoles), the letter is printed as `\uXXXX`.

Keywords:

- Keyword inflection is simple and English only.

Approvals:

- A `REJECT` is matched by the sha that the gate prints. The hash of the caption file (`sha256sum`, `Get-FileHash`) is a different one if the file ends with a newline or starts with a byte order mark, so a `REJECT` with it is taken for another caption and cancels nothing.

Receipts:

- The lock on the receipts file holds only between copies of postgate that have it (not 0.2.0 or older) and only where the drive supports file locks. We test it on local disks on Windows and Linux. Another program that writes to the same file is not kept out.

## Check it yourself

Each claim in the table below has a command that you can run in your clone. If a command shows something else than this page says, that is a defect, and you should report it.

| Claim | Command | It shows |
|---|---|---|
| The commands and outputs on this page are real. | `python -m unittest discover -s tests -p test_readme.py` | `OK` |
| The facts at the top are current, except the coverage. | `python tools/facts.py --check` | the same facts, exit code 0. It repeats the coverage number and does not judge it |
| The coverage number. | `python -m pip install coverage==7.18.0`, then `python tools/facts.py --check --measure` | on Linux with the Python named above: a table that ends with the number, exit code 0. Windows runs other lines and gives another number. CI runs this command on every pull request |
| Every defect in [DEFECTS.md](DEFECTS.md) is caught by its test. | `python tools/revert_check.py` | each fix undone in a temporary copy, `PROVEN` for each row |
| The same, with the real file from before each fix. | `python tools/revert_check.py --history` | `PROVEN` for each row; needs the full git history |
| Every promise in [GUARANTEES.md](GUARANTEES.md) is held by its test. | `python -m unittest discover -s tests -p test_guarantees.py` | `OK`: each promise is taken out of a copy of the code, and its test must then fail |
| No row of [FAIL-CLOSED.md](FAIL-CLOSED.md) ends with a pass. | `python -m unittest discover -s tests -p test_failclosed.py` | `OK`: each case is run through the command line |
| `postgate.py` opens no network connection and starts no program. | `python -m unittest discover -s tests -p test_facts.py` | `OK`: its imports are on a short list, it uses only `name`, `linesep`, `lseek` and `fstat` of `os`, and three watched runs reach nothing. Not a check of code you add |
| Every row of [CORRECTIONS.md](CORRECTIONS.md) fits the git history. | `python -m unittest discover -s tests -p test_docs.py` | `OK`; needs the full git history |
| All of it. | `python -m unittest discover -s tests` | `OK`; allow two minutes |

Coverage says which lines ran, not that each is checked.

## Mistakes and corrections

- [DEFECTS.md](DEFECTS.md): every defect that we fixed, with the day of the fix, the fix commit and the test that fails without the fix.
- [CORRECTIONS.md](CORRECTIONS.md): statements on these pages that were wrong, with what was said, from when to when, and what is true.
- [FAIL-CLOSED.md](FAIL-CLOSED.md) also lists the test runs that did not succeed, and why.
- [CHANGELOG.md](CHANGELOG.md): what changes for you, release by release.
- To report a problem: [SECURITY.md](SECURITY.md) for a caption that breaks a rule and still passes, an issue for anything else.

## How this is made

- Written by AI coding agents, directed by the owner, who is one person.
- Checked by CI on every pull request, and by a second agent session where the pull request says so.
- No person outside the project has reviewed the code.

The full statement is in [HOW-THIS-IS-MADE.md](HOW-THIS-IS-MADE.md). To change something, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Related projects

[postgate](https://github.com/BeeatriceAI/postgate) · [benchgate](https://github.com/BeeatriceAI/benchgate) · [genesis-recipes](https://github.com/BeeatriceAI/genesis-recipes)<br>
[ledgerchain](https://github.com/BeeatriceAI/ledgerchain) · [agentic-lab-playbook](https://github.com/danielargudin/agentic-lab-playbook) · [Qwen4-35B-A3B GGUF](https://rafikiaos.com/models/qwen4-35b-a3b-gguf/)

## Licence

Apache-2.0: see [LICENSE](LICENSE) and [NOTICE](NOTICE). If this saved you time, please consider giving the repository a star.
