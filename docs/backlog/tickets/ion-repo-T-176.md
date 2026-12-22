# ion-repo#T-176 · `ion repo fix` options: several rules, `--skip`, `--json`, `--pr`, `--dry-run --verify`
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t176-t195-fix-options, since 2026-12-22; code done in ion-score (same branch name, 2e54d17, `ion repo check` green); waits for the next ion-score release
- **Opened**: 2026-10-24
- **Effort**: M · **Owner**: @antoine-tena · **Due**: —
- **Origin**: review of `ion repo fix` asked by antoine, 24 October 2026

- [x] `--rule` takes several rules; `--skip RULE` leaves some out.
- [x] `--json`: the outcomes for the CI and the skills (`/repo:modernize`, kiln-bot).
- [x] `--pr`: the branch pushed and a pull request opened with the score before and after and
  the why of each commit (the base kiln-bot reuses, ion-repo#T-59).
- [x] `--dry-run --verify`: the checks run on the throwaway copy too.
- [ ] The reference and the README updated with the options
  (`tests/test_docs.py`).
- [ ] After the next ion-score release, on a branch of ion-repo (none of it can come before):
  raise `ion-score>=` in `pyproject.toml` and `uv.lock`; write in `docs/reference.md` (rows
  `ion repo fix` and `ion repo score`) and `README.md`: `--rule` several (repeated or `ID,ID`),
  `--skip`, `--json`, `--pr`, `--dry-run --verify`, `score --fix`, each rule's `[fix]` with
  `safety`, ruff and zizmor kept in pre-commit and CI; run `scripts/standard_pages.py` and
  `scripts/screenshots.py` (three `test_docs.py` tests fail otherwise: `fix --verify`
  undocumented, two pages of the standard and `ion-repo-grid.svg` behind); in `tests/test_bot.py`
  stub `ion_score.fixers.keepers.run_tool` (it runs uvx zizmor for real otherwise); `bot.body`
  may then reuse `ion_score.pull_request.body`.
