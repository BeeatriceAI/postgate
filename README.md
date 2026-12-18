# postgate

A fail-closed pre-publish check for social captions. You describe your rules in one JSON file; postgate reads a caption file and exits 1 with every reason if anything is off. It never posts and never calls a network.

## Problem

Captions get edited at the last minute: a link pushes X over the limit, tags go missing on one platform, a banned phrase sneaks back in, or the "approved" text is not the text that was posted. Prose checklists do not stop that. A command that must pass does.

## Design

- Per platform: max length (optional URL weight, as X counts links as a fixed length), hashtag count range, duplicates, hashtags in a first comment (Instagram style).
- Line 1 must state the subject in N plain words before any tag.
- Banned patterns (regex) over caption plus first comment.
- Keyword coverage: at least N phrases from your list, with simple inflection tolerance (`built in public` matches `build in public`).
- Optional approval binding: an approvals JSONL names `platform`, `caption_sha` (sha256 prefix of the exact caption) and `verdict: APPROVE`. Any edit changes the sha and voids the approval.
- Optional receipts JSONL: id, platform, sha, pass, problems.

## Install and use

Python 3.9+, no dependencies.

```
python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_pass.txt
python postgate.py --rules examples/rules.example.json --platform x --caption examples/caption_fail.txt
```

Build-machine output: the first prints `GATE PASS 8cd8caef3fd8  caption sha 5662ef6a86bf`; the second prints `GATE FAIL` with four reasons (duplicate hashtags, line 1, banned wording, keywords) and exits 1.

Tests: `python -I -B -m unittest discover -s tests` (11 tests).

## Measured results

None claimed. This is a rule checker; its value is that the rules run every time.

## Limits

- The example limits and hashtag ranges are examples: platforms change them, and X counts weighted characters, not simply code points. The check is deliberately simple and errs by using raw length when no weight is set.
- It checks form, not truth, tone or policy compliance. It does not know about platform AI-disclosure labels, links previews or media rules.
- Keyword matching is stemming-lite, English only.
- It cannot verify that an approval came from a real reviewer; it only checks the file names this exact caption.

## Honest comparison

Scheduling suites (Buffer, Hootsuite and similar) show character counters and previews in a UI. We did not find an open-source command-line gate that combines length, tags, keyword coverage and approval-to-exact-text binding with an exit code, but our search was quick (not exhaustive); if you know one, prefer it if it fits. postgate is small on purpose.

## License

Apache-2.0. See `HOW-THIS-IS-MADE.md`.

## More from the same author

- [genesis-recipes](https://github.com/BeeatriceAI/genesis-recipes): local-LLM benchmark recipes
- [benchgate](https://github.com/BeeatriceAI/benchgate): gated LLM benchmark for shared servers
- [ledgerchain](https://github.com/BeeatriceAI/ledgerchain): tamper-evident JSONL ledger
- [agentic-lab-playbook](https://github.com/danielargudin/agentic-lab-playbook): rules, skills and tested tools from an agent-run studio
- [Qwen4-35B-A3B GGUF quantized models](https://huggingface.co/rafikiaos/Qwen4-35B-A3B-GGUF-noimatrix) on Hugging Face
- Built by the rafikiAOS studio: shop, music, books, apps at [rafikiaos.com](https://rafikiaos.com)

## Commit-email guard

`tools/commit_email_check.py` (standard library only) fails CI if a commit author, committer or tagger email is not a GitHub noreply address; the few exceptions are listed in `.commit-email-allow`. Local guard: `cp tools/hooks/pre-push .git/hooks/pre-push`.
