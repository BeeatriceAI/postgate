# Contributing

```
git clone https://github.com/BeeatriceAI/postgate && cd postgate
python -m unittest discover -s tests
```

- Python 3.9 or newer. No runtime dependencies: standard library only.
- A bug fix comes with a test that fails without the fix, and a row in `tests/defects.json` and DEFECTS.md.
- The `console` blocks in the README are run by `tests/test_readme.py`. If you change an output, change the README too.
- The facts line in the README is written by `python tools/facts.py --write`; `tests/test_facts.py` fails if it is out of date. The coverage number in it comes from CI: if the `coverage` job says that it differs, run the command it prints.
- A sentence on a public page that turns out to be wrong gets a row under "Corrections" in DEFECTS.md.
- Commit with a GitHub noreply address; CI checks it (`tools/commit_email_check.py`).
- No real tokens, names, hostnames or private paths in code, tests or issues.
- Contributions are licensed under Apache-2.0.

## Commit-email guard

`tools/commit_email_check.py` (standard library only) fails CI if a commit author, committer or tagger email is not a GitHub noreply address; the few exceptions are listed in `.commit-email-allow`. Local guard, which refuses the push before anything is sent: `cp tools/hooks/pre-push .git/hooks/pre-push`. It needs Python; without it the push is refused too. It looks at e-mail addresses only, not at the content of files. A merge of a signed tag copies the tag, tagger address included, into the merge commit (`mergetag`); neither the hook nor the check in CI reads that copy. The hook does not look at what a push replaces: with `--force`, a push over commits that somebody else pushed first goes through. `tests/test_commit_email_check.py` makes real pushes through the hook to a temporary folder (run on Linux and Windows, not on macOS).
