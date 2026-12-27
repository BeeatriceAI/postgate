# How this is made

"We" on this page means the rafikiAOS studio, one owner and the AI coding agents that work for the owner. The code, the tests and these pages are written by those agents (Claude, made by Anthropic). The owner directs the work. The design comes from tools the owner used privately before this repository existed. Since 2026-12-22, every change has come in as a pull request. CI runs the tests on Linux and Windows on each pull request. A second agent session read some of the changes before they were merged and tried to break them, and what these reviews found is in DEFECTS.md, in the rows marked "review". On 2026-12-27, an audit by other agent sessions reproduced six more faults on the main branch, and they are in DEFECTS.md too. The sentences on this page that explain or persuade were worded by a different AI model from a list of facts, and that model runs locally and is not made by Anthropic. The agents then checked the sentences against the facts. No person outside the studio has reviewed the code, and there has been no security review by a person. A review by an AI is not a review by a person, and a merged pull request does not prove that a person read the change.

Where to check this:

- Pull requests and their CI runs: the repository's pull request list and Actions tab. `git log --first-parent origin/main` lists what went into `main`: since 2026-12-22 each entry names its pull request.
- Review findings and the audit: [DEFECTS.md](DEFECTS.md).
- Not checkable from this repository, and stated by the owner with the first published code on 2026-12-04: a person reviews a release before it is published, and no part of the code was copied from other projects.
