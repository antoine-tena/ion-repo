# ion-repo#T-484 · Post-release · `ion add repo` installs ion-repo by git (repository `ion`)
- **Type**: task
- **Priority**: 🟡 normal
- **Status**: todo — only after ion-repo#T-482 is merged and released
- **Opened**: 2026-12-16
- **Effort**: XS · **Owner**: —  · **Due**: —
- **Session**: claude sonnet low
- **Touches**: outside this repository; migration no; API contract no; front —
- **Origin**: ion-repo#T-482 (ion-repo off PyPI and Homebrew, stays public)

`ion add repo`, `ion outdated` and `ion upgrade repo` must treat ion-repo as a tool installed from GitHub (`uv tool install git+https://github.com/antoine-tena/ion-repo@<tag>`, latest tag by `git ls-remote`), never from PyPI: ion-repo has no release there after v0.4.11. In `antoine-tena/ion` (`Ion/ion/ion`), whose own code and tests are not touched by ion-repo#T-482.

- [ ] `ion add repo` on a machine without ion-repo installs the latest GitHub tag.
- [ ] `ion outdated --json` gives `source: git` for ion-repo (the session hook reads it, `tests/test_ion_tools.py` of ion-repo).
- [ ] `ion upgrade repo` upgrades from a GitHub tag.
