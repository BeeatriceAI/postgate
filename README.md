# postgate

[![tests](https://github.com/BeeatriceAI/postgate/actions/workflows/tests.yml/badge.svg)](https://github.com/BeeatriceAI/postgate/actions/workflows/tests.yml)
[![licence](https://img.shields.io/github/license/BeeatriceAI/postgate)](LICENSE)

postgate checks a social media caption against rules you put in a JSON file. It reads the caption from a file and lists every rule the caption breaks. If anything fails, it exits with code 1 so your publishing script can stop.

It never publishes a caption or makes a network request.

## In 30 seconds
A script or agent can publish a caption even when it breaks your posting rules. Put those rules in one JSON file and check each caption before publishing. Exit code 0 lets the next command run. The check runs without a network connection. The examples below show a caption that passes and one that fails.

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

Put it in front of whatever posts for you: `postgate --rules rules.json --platform x --caption post.txt && your-post-command`

| Exit code | Meaning |
|---|---|
| 0 | every rule passed |
| 1 | at least one rule failed; every reason is printed |
| 2 | the check could not run: unreadable file, broken JSON, unknown or wrong setting in the rules, the same key twice, receipt could not be written |

The test suite runs the commands above and compares the output.

## Problem

Captions get edited at the last minute: a link pushes X over the limit, tags go missing on one platform, a banned phrase sneaks back in, or the "approved" text is not the text that was posted. Prose checklists do not stop that. A command that must pass does.

## Design

- Per platform: max length (optional URL weight, as X counts links as a fixed length; with a weight set, a bare domain ending in `.com .net .org .io .ai .co .app .dev .me .uk` counts as a link too), hashtag count range, duplicates, hashtags in a first comment (Instagram style).
- Line 1 must state the subject in N plain words before any tag. A word needs at least one letter or digit, so emoji (keycaps included) and dashes do not count.
- Banned patterns (regex) over caption plus first comment, also with invisible characters removed, blank-looking letters read as spaces or removed, full-width letters folded, line breaks read as spaces, control characters removed, curly quotes made straight, every dash read as `-`, and the markdown marks `* _ ~` and backtick removed. `\b` in a pattern also counts as true next to a Thai, Lao, Burmese, Khmer, Japanese or Chinese letter, because these scripts have no spaces between words.
- Keyword coverage, whole words only: at least N phrases from your list, with simple inflection tolerance (`built in public` matches `build in public`).
- Optional approval binding: an approvals JSONL names `platform`, `caption_sha` (the full sha256 of the caption, as the gate prints it) and `verdict: APPROVE`. A first comment needs its own `first_comment_sha` in the same row. Any edit voids the approval, except white space added or removed at the two ends. A shortened sha, as version 0.1.0 used it, is refused with a message. The last matching row wins, so a later `REJECT` cancels an `APPROVE`. A `REJECT` does not have to be exact: a key that is left out fits any post, letter case does not count, and a shortened sha is enough. One that names no text, or a platform that is not in the rules file (`all`, a typo), is an error (exit 2), not skipped; leave the platform out to reject a text everywhere.
- Optional receipts JSONL: id, platform, sha, time (UTC), `rules_sha` (sha256 of the rules file as read), version, pass, problems. If the receipt cannot be written, the gate does not pass. Gates may run at the same time with one receipts file: each waits for its turn, at most 10 seconds.
- A rules file with an unknown setting is refused, so a misspelt rule cannot be skipped without notice. So is a rules or approvals file with the same key twice in one object, because JSON would keep only the last. Keys that start with `_` are notes: they may repeat, and so may keys inside them.

## Install

```
pip install git+https://github.com/BeeatriceAI/postgate
```

Or copy `postgate.py`: one file, Python 3.9 or newer, no dependencies.

## Approval bound to the exact text

`examples/approvals.example.jsonl` approves one caption. The approved one passes; a caption nobody approved does not:

```console
$ python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_pass.txt --approvals examples/approvals.example.jsonl
GATE PASS 8cd8caef3fd8  caption sha 5662ef6a86bfaa55894fb369692978e2471cac9e31d66709b00c93f6d4b673a5
$ python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_fail.txt --approvals examples/approvals.example.jsonl
GATE FAIL 9a45c472254c
... - no APPROVE for x caption sha ... (re-review after any edit)
```

## Example: a publisher that obeys the gate

`examples/dry_run_publisher.py` runs the gate and writes the caption into a local folder only if the gate exited with 0, printed only `GATE PASS` for this text, and wrote no error. White space at the two ends does not count, as in the gate; a text that is already there is not written again. It contacts no platform.

```console
$ python examples/dry_run_publisher.py --rules examples/rules.example.json --platform x --caption examples/caption_pass.txt --outbox outbox
PUBLISHED (dry run): 1 file in outbox
$ python examples/dry_run_publisher.py --rules examples/rules.example.json --platform x --caption examples/caption_fail.txt --outbox outbox
NOT PUBLISHED: the gate ended with exit code 1
...
```

`tests/test_dry_run_publisher.py` checks that the folder stays empty when a rule fails, the approval is missing or for other text, the rules file is broken, the receipt cannot be written, or the gate crashes, is killed, hangs, cannot be started or prints something else. It handles no first comments, and it does not cover what a real platform adds, such as an answer that gets lost.

Tests: `python -m unittest discover -s tests` (113 tests). CI runs the tests on Linux (Python 3.9, 3.12, 3.14) and Windows (3.12). [DEFECTS.md](DEFECTS.md) lists past defects; `python tools/revert_check.py` undoes each fix in a temporary copy and checks that its test then fails. [GUARANTEES.md](GUARANTEES.md) names the test for each promise of the gate; a test takes each promise out of a copy of the code and requires the named test to fail. [FAIL-CLOSED.md](FAIL-CLOSED.md) lists the ways a run can fail to check a caption, each run through the command line, and the four pull request runs that these checks stopped.

Coverage: CI measures line and branch coverage of `postgate.py` and fails under 97% (measured 99% on 2026-12-26, Windows, Python 3.14). The number says which lines ran, not that each is checked.

## Measured results

None claimed. This is a rule checker; its value is that the rules run every time.

## Limits

- A bare domain with an ending outside the list above is counted by its typed length. Markdown links and other markup are not parsed; only the marks `* _ ~` and backtick are removed before the banned-wording check. Removing them can also reject text that was fine (`2*3` matches a pattern for `23`).
- Hashtags are counted as before: a `#fragment` after a bare domain (`a.com/#install`) still counts as a tag.
- The lock on the receipts file holds only between copies of postgate that have it (not 0.2.0 or older) and only where the drive supports file locks. We test it on local disks on Windows and Linux, not on network drives or macOS. Another program that writes to the same file is not kept out.
- With `url_weight` set, a link ends at the first character that is not plain ASCII. Plain ASCII text directly behind a link still counts as part of it. A link with accented or Cyrillic letters in its path counts longer than the weight, so a caption that a platform would take can be refused.
- On an output that cannot show a letter of a reason (Japanese on some Windows consoles), the letter is printed as `\uXXXX`.
- A receipt says what was checked and with which rules file. It is not signed and can be edited.
- The example limits and hashtag ranges are examples: platforms change them, and X counts weighted characters, not simply code points. The check is deliberately simple and errs by using raw length when no weight is set.
- It checks form, not truth, tone or policy compliance. It does not know about platform AI-disclosure labels, links previews or media rules.
- In those scripts nothing marks the end of a word, so `\bphrase\b` is also found inside a longer word (a pattern for 保証, "guarantee", refuses 保証人, "guarantor"). To let one such word pass, name it in the pattern: `\b保証(?!人)\b` still refuses 保証 and lets 保証人 pass. Other longer words stay refused until you name them too. We tried a few made-up sentences in each language; nobody who reads all of them has checked it. Keywords and the word count of line 1 still need spaces or punctuation there.
- Korean endings are attached to the word: leave out the last `\b` to find them. In Hindi and other scripts with vowel signs, `\b` after such a sign does not match; leave it out there too.
- Write patterns with straight quotes and a plain `-`: they then also find curly quotes and other dashes in the text. In the pattern itself only a curly apostrophe between two letters is read as a straight one; a pattern with a long dash finds only the long dash. A pattern without letters or digits is about a sign, not a phrase, and sees the signs as they were written. Guillemets (`« »`) are not read as quotes, and a phrase written without its apostrophe or hyphen (`dont`, `must have`) needs its own pattern.
- Keyword inflection is simple and English only.
- Look-alike letters from other alphabets (a Cyrillic letter inside a Latin word) are not folded, so a banned phrase written that way gets through.
- A `REJECT` is matched by the sha that the gate prints. The hash of the caption file (`sha256sum`, `Get-FileHash`) is a different one if the file ends with a newline or starts with a byte order mark, so a `REJECT` with it is taken for another caption and cancels nothing.
- It cannot verify that an approval came from a real reviewer; it only checks the file names this exact caption.

## Honest comparison

Scheduling suites (Buffer, Hootsuite and similar) show character counters and previews in a UI. We did not find an open-source command-line gate that combines length, tags, keyword coverage and approval-to-exact-text binding with an exit code, but our search was quick (not exhaustive); if you know one, prefer it if it fits. postgate is small on purpose.

## License

Apache-2.0. See `HOW-THIS-IS-MADE.md`.

If this saved you time, please consider giving the repository a star.

## More from the same author

- [genesis-recipes](https://github.com/BeeatriceAI/genesis-recipes): local-LLM benchmark recipes
- [benchgate](https://github.com/BeeatriceAI/benchgate): gated LLM benchmark for shared servers
- [ledgerchain](https://github.com/BeeatriceAI/ledgerchain): tamper-evident JSONL ledger
- [agentic-lab-playbook](https://github.com/danielargudin/agentic-lab-playbook): rules, skills and tested tools from an agent-run studio
- [Qwen4-35B-A3B GGUF quantized models](https://huggingface.co/rafikiaos/Qwen4-35B-A3B-GGUF-noimatrix) on Hugging Face
- Built by the rafikiAOS studio: shop, music, books, apps at [rafikiaos.com](https://rafikiaos.com)

## Commit-email guard

`tools/commit_email_check.py` (standard library only) fails CI if a commit author, committer or tagger email is not a GitHub noreply address; the few exceptions are listed in `.commit-email-allow`. Local guard, which refuses the push before anything is sent: `cp tools/hooks/pre-push .git/hooks/pre-push`. It needs Python; without it the push is refused too. It looks at e-mail addresses only, not at the content of files. A merge of a signed tag copies the tag, tagger address included, into the merge commit (`mergetag`); neither the hook nor the check in CI reads that copy. The hook does not look at what a push replaces: with `--force`, a push over commits that somebody else pushed first goes through. `tests/test_commit_email_check.py` makes real pushes through the hook to a temporary folder (run on Linux and Windows, not on macOS).
