# ion-repo#T-458 · `ion repo ci`: progress in percent while it runs
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: done, to close — branch feat/t458-t354-ci-progress, 2026-12-22: already on develop since 36cd9aa0 (16 December); checked box by box, tried on a generated repo (first run in steps, second in time, `ci status` from another process), a test added for the line printed while a step goes on
- **Opened**: 2026-11-30
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Session**: sonnet, medium
- **Touches**: `ion repo ci` (runner, logs dir), no migration, no API contract, no front
- **Release**: v0.5.8
- **Origin**: annski release v3.5.0: a 40-minute run gave no way to tell how far it was

- [x] Each job's duration is kept per repo after a run (beside `~/.cache/ion-repo/ci/logs/`).
- [x] While running, `ion repo ci` prints a progress line, `NN % · ~MM min left`, after each step
  and at least every minute, from the previous run's durations (jobs running in parallel counted
  by their longest); first run: steps done / steps total, marked as such.
- [x] `ion repo ci status` prints the same line for the run in progress (pid file), so another
  session can read it without tailing logs.
- [x] Tests: estimate from stored durations, first run without history, a job longer than
  expected caps at 99 %.
