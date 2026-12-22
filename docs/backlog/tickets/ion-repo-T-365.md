# ion-repo#T-365 · Claude can't call a task done with new findings: a Stop hook
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-27
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: review of similar public projects, 26 October 2026 (`Heyosseus/sloppy`'s finish
  check)

Planned in v0.8.4, "Only what changed, right after each edit". ion-repo checks each file after an
edit (`check_file.py`, `PostToolUse`) but has no `Stop` hook: Claude can say "done" with a
finding still open.
- [ ] A `Stop` hook runs the charter (then the grid, with ion-repo#T-238's `--changed`) on the files the
  session changed and hands Claude the findings at or above a threshold.
- [x] Only what the session introduced: a finding the file already had is never reported, so
  Claude doesn't wander off fixing code nobody asked it to touch.
- [x] It blocks once per stop: a false alarm costs one round trip, not the session; if the check
  can't run (no git, a broken config), Claude carries on.
- [x] The threshold is a `ion repo set` key; its cost per stop measured and written in the reference.

Left (after the 22 December 2026 slice, `stop_check.py` + `charter introduced`): the first box's grid half.
The charter runs on the files edited with Edit or Write; the grid (`ion repo score`) does not:
ion-repo#T-238's `--changed` is not built, and a whole score takes several seconds, twice for a
before and an after. When J11 lands, `stop_check.py` calls it beside `charter introduced`.
