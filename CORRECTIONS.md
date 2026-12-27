# Corrections

This page lists statements that this repository published and that were wrong. Each row gives what was said, where and from when to when, and what is true. Defects in the code are listed in DEFECTS.md, not here.

The column "Until" says how the statement stopped being wrong:

- words removed: the words were taken out of the page.
- code fixed: the code was changed so that the words hold. The defect is a row of [DEFECTS.md](DEFECTS.md), with the test that fails without the fix.

| Id | What was said | Where | From | Until | What is true |
|---|---|---|---|---|---|
| later-reject-cancels | "The last matching row wins, so a later `REJECT` cancels an `APPROVE`." | `README.md` | 2026-12-22 (`2d89622`) | 2026-12-27 (`12d16a9`, code fixed) | A `REJECT` was skipped without a word unless its platform and both hashes were written exactly as in the `APPROVE`. With a key left out, a hash in capitals or a platform that is not in the rules, the gate passed. Release 0.2.0 still does this. |
| receipt-or-no-pass | "If the receipt cannot be written, the gate does not pass." | `README.md` | 2026-12-22 (`2d89622`) | 2026-12-27 (`8927dd0`, code fixed) | On Windows, gates that ran at the same time with one receipts file printed `GATE PASS`, and some of their receipts were gone. Nothing showed the loss. Release 0.2.0 still does this. |
| receipt-guarantee | "A receipt that was asked for and cannot be written is not a pass." | `GUARANTEES.md` | 2026-12-23 (`65d2e9d`) | 2026-12-27 (`8927dd0`, code fixed) | As in the row above. |
| misspelt-rule-not-skipped | "so a misspelt rule cannot be skipped without notice" | `README.md` | 2026-12-22 (`2d89622`) | 2026-12-27 (`7040fc1`, code fixed) | A key that was there twice in the rules file replaced the first one without notice, so a rule could still be lost. Release 0.2.0 still does this. |
| every-reason-printed | "at least one rule failed; every reason is printed" | `README.md` | 2026-12-22 (`2d89622`) | 2026-12-27 (`f03a5ee`, code fixed) | On Windows, a reason with letters that the output could not show ended with exit 2, and the reason was not printed. The caption was refused either way. Release 0.2.0 still does this. |
| over-the-limit-refused | "A caption over the platform limit is refused." | `GUARANTEES.md` | 2026-12-23 (`65d2e9d`) | 2026-12-27 (`c825251`, code fixed) | With `url_weight` set, text written directly behind a link was not counted, so a caption far over the limit passed. Release 0.2.0 still does this. The guarantee now names the limit in the rules file: how a platform counts is not tested. |
| found-in-under-a-minute | "were found in under a minute" | `CHANGELOG.md` | 2026-12-22 (`6295528`) | 2026-12-27 (`db76c15`, words removed) | The two captions exist and are in the test suite. The time was not written down, and no script repeats the search. |
| coverage-typed-by-hand | "measured 99% on 2026-12-26, Windows, Python 3.14" | `README.md` | 2026-12-26 (`b5b3454`) | 2026-12-27 (`296736b`, words removed) | True on that day. After the fixes that were merged on 2026-12-27, CI measured 98% on Linux (run 52098038016), and the page still said 99%. The number was typed by hand. `tools/facts.py` now writes it, and CI fails if it is not the measured one. |

Check it yourself: `python -m unittest discover -s tests -p test_docs.py`. For every row it takes the file from git at the two commits named, and requires the words to be in the file at the first commit and just before the second. For "words removed" they must be gone at the second commit and absent today. For "code fixed" the second commit must be the fix commit of a defect in `tests/defects.json`. The dates must be those of the commits. Without the git history (a downloaded archive) that part is skipped, and the test says so.

What this does not show: that the list is complete. It holds what we found.
