# ion-repo#T-482 · ion-repo never goes on PyPI again, nor on Homebrew; it stays public
- **Type**: task
- **Priority**: 🟠 important
- **Status**: in progress — branch chore/t482-private, since 2026-12-16 (Sonnet, antoine's override of the Session field); code and docs done, the steps outside the repository are the Post-release tickets ion-repo#T-483 to ion-repo#T-486
- **Opened**: 2026-12-16
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude opus low · agy gemini-4-neon low, chore/t482-private
- **Touches**: `.github/workflows/pypi.yml`, `scripts/`, `src/ion_repo/`, `plugins/repo/`, both references, READMEs; migration no; API contract no; front —
- **Origin**: antoine, 16 December 2026: never publish ion-repo on PyPI again. First written as "and make the repository private"; the same day antoine kept it public, so the CI strategy (a public `ion-repo-ci` satellite) and every visibility step were dropped.

Done on 16 December 2026: the `pypi` workflow is disabled on GitHub (`gh workflow disable pypi.yml`),
so no tag publishes anything, GitHub Release and Homebrew formula included.

- [x] `pypi.yml` builds the packages and makes the GitHub Release (notes from the changelog,
  packages attached, build provenance attestation); no publish job, no Homebrew job.
- [x] `scripts/homebrew_formula.py` and `tests/test_homebrew.py` removed.
- [x] Install and upgrade go through git only: `versions.py` (`install_source` is `git` or
  `folder`, `upgrade_command` is `git+…@<tag>`), `install.py`, the session hook's update command.
  A copy still installed from PyPI is replaced by a git install at the next upgrade.
- [x] Docs: install lines (READMEs without the PyPI badge, `uvx` and `brew`), both references,
  `SECURITY.md`, `CLAUDE.md`, `.claude/rules/releases.md`, the adopt, update and release skills.
- [ ] After the merge, the steps outside the repository: ion-repo#T-483 (enable the workflow),
  ion-repo#T-484 (`ion add repo` in `ion`), ion-repo#T-485 (Homebrew tap and secrets),
  ion-repo#T-486 (the flow drawings).
- [ ] antoine to settle: ion-repo#T-03's bar ("`uvx kiln-cli score` works from an empty cache",
  "promoted on PyPI") assumed PyPI; without it the launch's install line is `uv tool install
  git+https://github.com/antoine-tena/ion-repo` (one tool of the family, `ion-sh`, stays on PyPI).

## Files
- `.github/workflows/pypi.yml`, `scripts/homebrew_formula.py` — edit, remove
- `src/ion_repo/versions.py`, `install.py`, `shipping.py`, `plugins/repo/hooks/session_start.py` — edit
- `tests/test_tool_update.py`, `test_session_start.py`, `test_homebrew.py` — test

## Done when
The tests above pass; nothing in the repository can publish to PyPI or the Homebrew tap; the tool's
upgrade works from a git install.
