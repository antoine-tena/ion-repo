# ion-repo#T-461 · Decide whether the status line is rewritten in Rust
- **Type**: idea
- **Priority**: ⚪ background
- **Status**: blocked — waiting for the figures of ion-repo#T-460
- **Opened**: 2026-12-01
- **Effort**: L · **Owner**: — · **Due**: —
- **Session**: claude sonnet high
- **Touches**: no backend; migration no; API contract no; plugins/repo/scripts/statusline.py, src/ion_repo/statusline.py, packaging
- **Release**: v0.5.8
- **Origin**: session of 1 December 2026, on the refresh cost measured by ion-repo#T-460

Every session reruns the status line every 5 s. Caching removes the repeated work, not the cost of
starting Python: about 65 ms of start and imports, and the script, run as `__main__`, compiled at
each run (about 25 ms). A native program removes both.

- [ ] After ion-repo#T-460: measure what is left per run, and how much of it is Python's own.
- [ ] Decide with the user from those figures: rewrite (and how it is built and shipped per
  platform), a lighter Python entry point (a compiled module behind a small script), or nothing.
- [ ] If rewritten: same output on the same state, proved on fixture repos before the switch.

## Files
- `plugins/repo/scripts/statusline.py` — source of truth (what is displayed)
- `src/ion_repo/statusline.py` — edit (the command written in Claude Code's settings)
- `tests/test_statusline.py` — test

## Done when
The decision and its figures are written here; if a rewrite is chosen, its own tickets exist.
