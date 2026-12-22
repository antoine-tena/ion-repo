# ion-repo#T-116 · An accessible CLI: `NO_COLOR`, `--plain`, screen readers, CI logs
- **Type**: improvement
- **Priority**: ⚪ background
- **Status**: todo — the bare message printed by ion-score's develop since 2026-12-22; waits for its next release ([the list](../releases/README.md#waits-for-ion-scores-next-release))
- **Opened**: 2026-10-16
- **Effort**: S · **Owner**: a contributor (good first issue at the launch) · **Due**: —
- **Origin**: growth review, second batch, 16 October 2026

- [x] `--plain` (anywhere on the line) and `NO_COLOR` give the output of a pipe: no spinner, no
  banner, no box, words for `doctor`, `status`, `version`, `update --all`, `ion repo dev` and errors
  (feat/t116-accessible-cli, 2026-12-22).
- [ ] The closing line still opens with `✓`: `ui.success` lives in ion-score and prints it unstyled
  too. Print the bare message there (`ui.error`: `ion-repo: …`), release ion-score, raise the
  dependency here, then drop the `ui.is_styled(sys.stderr)` branch of `cli.main`.
  Printing done in ion-score (`ui.success`, `ui.error`, test `test_ui.py`), 22 December 2026.
  Left: its release, the dependency here, the branch of `cli.main`.
