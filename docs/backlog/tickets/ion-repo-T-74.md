# ion-repo#T-74 · The roadmap worked unattended: one gap, one pull request
- **Type**: idea
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-16
- **Effort**: L · **Owner**: @antoine-tena · **Due**: —
- **Origin**: growth review, 16 October 2026; rewritten 17 October 2026 (v0.6.0: Claude closes
  the gaps alone)

- [ ] Headless Claude Code takes the roadmap of ion-repo#T-129 item by item, each in its own worktree,
  and opens a pull request when the checks pass and the gap has left the score; it never
  merges.
- [x] A budget per item and per night in session time, said before it starts and kept within
  the Pro quota; one item at a time (no fleet); a report in the morning.

`ion repo modernize run` is written and tested with a fake `claude` and a fake `gh`
(`tests/test_modernize_run.py`). Left, for the first box: a real run by antoine in his terminal (three
ok), on a repo with an open roadmap item, to prove the `claude -p` flags, the session's permissions
and the pull request. The Pro quota is kept by the time caps and by stopping at Claude's first
failure; the quota itself is not read.
