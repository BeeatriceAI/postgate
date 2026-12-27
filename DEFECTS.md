# Defects found and fixed

Real defects of this repository, each with the commit that fixed it and the test that watches for it. The first commit is from 2026-12-04. All of these were found in our own reviews and testing and fixed between 2026-12-22 and 27; none came from a user report. Rows marked "review" are gaps that a second review found in an earlier fix before that fix was merged; the gap itself can be older than that fix.

| Id | Fixed | What went wrong | Fix commit | Regression test |
|---|---|---|---|---|
| first-comment-not-covered | 2026-12-22 | An approval covered only the caption, so the first comment could be changed after the review. | `2d89622` | `test_regressions.Approval.test_first_comment_edit_voids_the_approval` |
| early-approve-wins | 2026-12-22 | An early `APPROVE` won over a later `REJECT` of the same text. | `2d89622` | `test_regressions.Approval.test_later_reject_beats_an_earlier_approve` |
| misspelt-setting | 2026-12-22 | A misspelt setting in the rules file was ignored, so that rule never ran. | `2d89622` | `test_regressions.Cli.test_a_misspelt_limit_does_not_let_a_long_caption_pass` |
| lost-receipt | 2026-12-22 | A receipt that was asked for and could not be written was ignored, and the gate passed. | `2d89622` | `test_regressions.Cli.test_receipt_that_cannot_be_written_fails_the_gate` |
| hidden-banned-wording | 2026-12-22 | A banned phrase with a zero-width character, a line break or a full-width letter inside it passed. | `2d89622` | `test_regressions.Text.test_banned_wording_split_by_invisible_or_wide_characters` |
| uncounted-hashtags | 2026-12-22 | Hashtags with accents, in other scripts or one letter long were not counted. | `2d89622` | `test_regressions.Text.test_non_ascii_and_one_letter_hashtags_count` |
| link-fragment-as-hashtag | 2026-12-22 | `#install` inside a link was counted as a hashtag. | `2d89622` | `test_regressions.Text.test_numbers_and_link_fragments_are_not_hashtags` |
| keyword-inside-a-word | 2026-12-22 | A keyword matched inside another word ("ai" in "said"). | `2d89622` | `test_regressions.Text.test_keyword_must_be_a_whole_word` |
| byte-order-mark | 2026-12-22 | A byte order mark, as some Windows editors add, counted as text and changed the approval sha. | `2d89622` | `test_regressions.Cli.test_windows_byte_order_mark_does_not_change_the_result` |
| short-approval-sha | 2026-12-22 | Approvals used 12 characters of the sha256; two different captions with the same short id could share one approval. | `6295528` | `test_regressions.Approval.test_two_captions_with_the_same_short_id_do_not_share_an_approval` |
| more-invisible-characters | 2026-12-22 | The fix for hidden-banned-wording missed variation selectors and letters that look like a blank. (review) | `6295528` | `test_regressions.Text.test_banned_wording_split_by_variation_selectors_or_blank_letters` |
| symbols-as-words | 2026-12-22 | Emoji and dashes counted as plain words on line 1. | `886d1b2` | `test_regressions.Cycle2.test_emoji_and_dashes_are_not_plain_words` |
| bare-domain-length | 2026-12-22 | With `url_weight` set, a link typed without `http://` was counted by its typed length, so a caption could be over the limit and pass. | `886d1b2` | `test_regressions.Cycle2.test_bare_domain_is_weighted_as_a_link` |
| markdown-marks | 2026-12-22 | Markdown marks inside a banned phrase (`click the **link**`) hid it. | `886d1b2` | `test_regressions.Cycle2.test_markdown_marks_do_not_hide_banned_wording` |
| domain-like-hashtags | 2026-12-22 | The fix for bare-domain-length removed `#open.ai` as a link, so such hashtags were no longer counted. (review) | `d573ba2` | `test_regressions.Cycle2Review.test_domain_like_hashtags_cannot_slip_past_the_hashtag_rules` |
| free-standing-mark | 2026-12-22 | The fix for markdown-marks missed a mark that stands alone (`click the * link`). (review) | `d573ba2` | `test_regressions.Cycle2Review.test_a_free_standing_markdown_mark_does_not_hide_banned_wording` |
| keycaps-as-words | 2026-12-22 | The fix for symbols-as-words missed keycap emoji and signs such as the trade mark sign. (review) | `d573ba2` | `test_regressions.Cycle2Review.test_keycaps_and_letter_like_emoji_are_not_plain_words` |
| guard-skips-pull-requests | 2026-12-22 | The commit e-mail check in CI passed a pull request without looking at its commits: there is no local branch there, and only branches and tags were checked. | `930898f` | `test_commit_email_check.Guard.test_a_commit_that_is_on_no_local_branch_is_checked` |
| hook-skips-without-python | 2026-12-23 | The pre-push hook let a push through without any check when it found no Python. | `148904e` | `test_commit_email_check.RealPush.test_the_hook_stops_the_push_if_it_finds_no_python` |
| hook-takes-a-placeholder | 2026-12-23 | If `python3` was only a placeholder that prints a hint, as Windows can have, the hook used it and refused every push, although `python` worked. | `c98c1c9` | `test_commit_email_check.RealPush.test_a_python3_that_only_prints_a_hint_is_passed_over` |
| hook-trusts-exit-code-0 | 2026-12-23 | The fix for hook-takes-a-placeholder took any program that ended with exit code 0 for Python, so a placeholder like that let the push through unchecked. (review) | `29daf96` | `test_commit_email_check.RealPush.test_a_hint_that_reports_success_is_not_taken_for_python` |
| hook-bad-object | 2026-12-23 | If somebody else had pushed first, the hook stopped with `bad object` instead of git's own advice to fetch. | `c98c1c9` | `test_commit_email_check.RealPush.test_if_somebody_else_pushed_first_git_says_so` |
| hook-skips-the-tagger | 2026-12-23 | The hook let an annotated tag through whose tagger address is not a noreply address; only the check in CI looked at taggers. | `c98c1c9` | `test_commit_email_check.RealPush.test_the_hook_checks_the_tagger_of_a_pushed_tag` |
| no-word-edge-without-spaces | 2026-12-23 | A banned pattern with `\b` missed a phrase inside a line of Japanese, Chinese, Thai, Lao, Khmer or Burmese, because these are written without spaces. | `509d7db` | `test_regressions.NoSpacesBetweenWords.test_a_banned_phrase_is_found_when_more_letters_follow` |
| empty-option-skips-check | 2026-12-23 | An empty `--approvals` (a shell variable that was not set) let a caption pass without any approval; an empty `--first-comment` or `--receipts` skipped the comment or the receipt. | `b7905b7` | `test_regressions.Cli.test_an_empty_option_value_does_not_switch_a_check_off` |
| torn-receipt-line | 2026-12-24 | After a run that was stopped while writing a receipt, the next receipt was appended to the cut-off line and could not be read. | `e80f7e3` | `test_regressions.Cli.test_a_cut_off_receipt_line_does_not_take_the_next_receipt_with_it` |
| reject-with-other-keys | 2026-12-27 | A later `REJECT` was skipped without a word if it left out the platform or the first comment, or had the hash in capitals, and the gate passed. | `e2643dc` | `test_regressions.ARejectCounts.test_a_reject_that_names_the_post_in_another_way_cancels` |
| quotes-and-dashes | 2026-12-27 | A curly apostrophe or quote, another dash, a control character or separate accents hid a banned phrase. | `3aa5d3d` | `test_regressions.QuotesAndDashes.test_a_banned_phrase_with_other_quotes_dashes_or_accents_is_found` |
| repeated-key | 2026-12-27 | A key that was there twice in the rules or approvals file replaced the first one, so a limit, a banned phrase or a `REJECT` was lost and the gate passed. | `7040fc1` | `test_regressions.RepeatedKeys.test_a_repeated_key_is_an_error_not_a_lost_rule` |
| receipts-overwritten | 2026-12-27 | On Windows, gates that ran at the same time could write their receipts over each other: `GATE PASS`, and no receipt. | `8927dd0` | `test_regressions.ReceiptsAtTheSameTime.test_a_gate_waits_until_the_other_one_has_written_its_receipt` |
| reject-for-unknown-platform | 2026-12-27 | The fix for reject-with-other-keys still skipped a `REJECT` for this text without a word if its platform was not in the rules (`all`, `twitter`, a typo). (review) | `12d16a9` | `test_regressions.ARejectCounts.test_a_reject_for_a_platform_that_is_not_in_the_rules_is_an_error` |
| text-behind-a-link | 2026-12-27 | With `url_weight` set, text written directly behind a link counted as part of the link, so a caption far over the limit passed. | `c825251` | `test_regressions.TextBehindALink.test_text_directly_behind_a_link_counts_by_its_length` |
| reason-not-shown | 2026-12-27 | On Windows, a reason with letters that the output cannot show (a banned pattern in Japanese) ended with exit 2 and an encoding message, not with exit 1 and the reason. The caption was refused either way. | `f03a5ee` | `test_regressions.AReasonTheOutputCannotShow.test_the_reason_is_printed_with_such_letters_escaped` |

One more defect is not in the table, because it is a file mode and not a text: `tools/hooks/pre-push` was not marked as executable, so on Linux git ignored the hook after the `cp` in the README and pushed without a check (macOS not tried). Found on 2026-12-22 by the first test that makes a real `git push`; the three tests `test_the_hook_...` in `tests/test_commit_email_check.py` fail on Linux without the mode.

Check it yourself:

```
python tools/revert_check.py             # undo each fix in a temporary copy
python tools/revert_check.py --history   # use the file from git before and at each fix commit
```

For every row the named test has to fail without the fix, with the expected message, and pass with it. The test suite runs the first command; CI also runs the second. The undone passages are in `tests/defects.json`; they bring the old behaviour back, but are not always the old code word for word. The second command uses the real old file.

Of the seven rows from `reject-with-other-keys` to `reason-not-shown`, six come from an audit on 2026-12-27; the one marked "review" does not. What these fixes do not cover:

- `reject-with-other-keys`: a `REJECT` whose hash is not the one the gate prints, such as the hash of a file that ends with a newline, is still taken for another text.
- `reject-for-unknown-platform`: Python code that calls `approval_problems()` directly has to pass the known platforms; without them such a row is still skipped. A typo that is the name of another platform in the rules cannot be noticed.
- `text-behind-a-link`: a link now ends at the first character that is not plain ASCII. Plain ASCII text directly behind a link still counts as part of it. A link with accented or Cyrillic letters in its path counts longer than `url_weight`, so a caption that a platform would take can be refused. Hashtags are counted as before: there a link still ends at white space.
- `reason-not-shown`: the escaped form (`\u4fdd\u8a3c`) is hard to read. To see the letters, give Python a UTF-8 output, for example with `PYTHONIOENCODING=utf-8`.
- `quotes-and-dashes`: other signs, look-alike letters and a phrase without its apostrophe or hyphen still get through; see the limits in the README.
- `repeated-key`: only the two files the command line reads are checked. Python code that calls `check()` with its own dictionaries has to look for itself.
- `receipts-overwritten`: older copies of postgate, other programs, network drives and macOS. The test shows that a gate waits for its turn. `test_every_pass_of_gates_run_at_the_same_time_has_its_receipt` runs four processes at once; on Windows a second test takes the lock away and checks that receipts are then lost. On Linux that is not tested, because the system itself appends one line after the other there.

What this does not show: that the list is complete, that a defect cannot come back in a form the test does not cover, or that there are no others.

Statements on these pages that were wrong, as opposed to defects in the code, are in [CORRECTIONS.md](CORRECTIONS.md).
