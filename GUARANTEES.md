# What the gate promises, and the test for each promise

postgate checks the form of a text and a file that names it. It never posts, and it cannot tell who wrote an approval: see the limits in the README.

Check it yourself: `python -m unittest discover -s tests -p test_guarantees.py`. For every row it takes the guarantee out of the code in a temporary copy and requires the named test to fail, with the expected message; with the unchanged code the test has to pass. The passages it changes are in `tests/guarantees.json`.

| Id | Guarantee | Test |
|---|---|---|
| too-long | A caption over the limit that the rules file sets for the platform is refused. | `test_postgate.T.test_too_long` |
| banned-wording | A banned pattern found in the text refuses it. | `test_postgate.T.test_banned` |
| quotes-and-dashes | A banned phrase is found if the text has curly quotes, another dash, a control character or separate accents where the pattern has the plain sign. | `test_regressions.QuotesAndDashes.test_a_banned_phrase_with_other_quotes_dashes_or_accents_is_found` |
| approval-binds-the-text | An approval counts only for the exact caption it names. | `test_postgate.T.test_approval_bound_to_caption` |
| later-verdict-wins | A later verdict for the same text replaces an earlier one. | `test_regressions.Approval.test_later_reject_beats_an_earlier_approve` |
| reject-cancels | A `REJECT` for this text after its `APPROVE` refuses it, also if the `REJECT` leaves out the platform or the first comment or writes the hash in capitals. | `test_regressions.ARejectCounts.test_a_reject_that_names_the_post_in_another_way_cancels` |
| unknown-setting | A misspelt setting in the rules file is an error; it is not ignored. | `test_regressions.Rules.test_misspelt_rule_is_refused_not_ignored` |
| repeated-key | A key that is there twice in one object of the rules or approvals file is an error; no rule and no `REJECT` is lost that way. | `test_regressions.RepeatedKeys.test_a_repeated_key_is_an_error_not_a_lost_rule` |
| cannot-check-exit-2 | A caption or rules file that cannot be read, or an approval row that is not a JSON object, ends with exit 2, not with a pass. A missing approvals file counts as no approval (exit 1). | `test_regressions.Cli.test_inputs_it_cannot_read_exit_2_without_a_traceback` |
| lost-receipt | A receipt that was asked for and cannot be written is not a pass. | `test_regressions.Cli.test_receipt_that_cannot_be_written_fails_the_gate` |
| one-receipt-at-a-time | Gates that run at the same time with one receipts file write one after the other; a gate that cannot get its turn is not a pass. | `test_regressions.ReceiptsAtTheSameTime.test_a_gate_waits_until_the_other_one_has_written_its_receipt` |
| empty-option | An empty `--approvals`, `--first-comment` or `--receipts` is an error; the check is not skipped. | `test_regressions.Cli.test_an_empty_option_value_does_not_switch_a_check_off` |

Not in the table, because no test of ours shows it: that the lock on the receipts file works on a network drive or macOS, or against another program or an older postgate that writes to the same file, that a banned phrase is found in every writing system or behind look-alike letters (the README names cases that get through), that a platform counts length the way the rules file does, and that a `REJECT` counts if its hash is not the one the gate prints (it is then taken for another text).
