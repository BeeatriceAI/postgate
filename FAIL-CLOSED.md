# Cases where the check cannot pass

Exit 0 is the only pass. 1 means the text was refused, 2 means the check could not run. `tests/test_failclosed.py` runs each row through the command line, requires the exit code and requires that `GATE PASS` is not printed; it also holds this table to its list.

```
python -m unittest discover -s tests -p test_failclosed.py
```

| Case | Exit |
|---|---|
| rules file missing | 2 |
| rules file is not JSON | 2 |
| rules file is empty | 2 |
| rules file has no platforms | 2 |
| misspelt setting | 2 |
| limit given as text | 2 |
| banned pattern is not a regex | 2 |
| the same setting twice | 2 |
| caption file missing | 2 |
| caption is not UTF-8 | 2 |
| caption is empty | 1 |
| platform not in the rules | 1 |
| first comment file missing | 2 |
| approvals file missing | 1 |
| approvals file empty | 1 |
| approvals file is not JSON | 2 |
| approval row is not an object | 2 |
| approval without a caption hash | 1 |
| the same key twice in an approval row | 2 |
| REJECT after the APPROVE, with other keys | 1 |
| REJECT for a platform that is not in the rules | 2 |
| REJECT that names no text | 2 |
| empty --approvals value | 2 |
| empty --first-comment value | 2 |
| empty --receipts value | 2 |
| receipt cannot be written | 2 |

What this does not show: that a publisher calls the gate, or obeys its exit code. `examples/dry_run_publisher.py` shows one that does; it posts nothing. A program that ignores a non-zero exit is not stopped by postgate. Other ways an input can be wrong may exist.

## Test runs that did not succeed

Between the first test run on 2026-12-22 and 2026-12-27, six test runs did not succeed, and two succeeded only at the second attempt. Four of the six stopped a change on its pull request, before it was merged. Read from the run logs:

| Run | Branch | Why |
|---|---|---|
| 51082680607 | `improve-20261222` | No test failed. The Linux machine had no Python 3.9, so that job failed. The macOS job got no machine and ended as cancelled. |
| 51083121947 and 51097900982 | `improve-20261222` | Success, but only at the second attempt. At the first, the macOS job got no machine. |
| 51102537496 | `main` | No test failed. The macOS job got no machine and ended as cancelled. The job was then removed. |
| 51250727758 | `lead/loop-c4-20261222` | Real push tests: `tools/hooks/pre-push` was not executable on Linux, so git ignored the hook. See the note in DEFECTS.md. |
| 51463216410 | `cycle7-empty-option` | The revert check: the test listed for `empty-option-skips-check` failed for a different reason than the defect, so it proved nothing yet. |
| 51464711149 | `cycle7-empty-option` | The guarantee check: with `unknown-setting` taken out, the test failed at another line than the one declared. |
| 51568379098 | `cycle8-torn-receipt` | The revert and guarantee checks: the change moved the code that `lost-receipt` points at, so that row no longer applied. |

Run pages: `https://github.com/BeeatriceAI/postgate/actions/runs/<run>` (GitHub removes old logs after a while).
