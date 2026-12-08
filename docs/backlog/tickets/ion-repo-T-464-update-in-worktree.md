# ion-repo#T-464 · `ion repo update` on `develop` works in a worktree, never switches the main tree
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: in progress — branch fix/t464-update-worktree, since 2026-12-08
- **Opened**: 2026-12-08
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet low
- **Touches**: src/ion_repo/update.py; tests
- **Release**: v0.4.13
- **Origin**: emberstudio studio, 2026-12-08: run from the main tree on `develop` while another session
  held a release worktree, the update switched the main tree to `chore/ion-repo-update` and left
  conflicts there; the charter and the user's rules forbid switching the main tree's branch

`leave_protected_branch` (`src/ion_repo/update.py`) runs `git switch -c` in place. On a protected
branch it should create `.claude/worktrees/ion-repo-update` on the work branch (same naming when it
exists) and run the update there, then say where it is; from a worktree or a non-protected branch,
unchanged. `--all` and `--rehearse` keep working.

## Files
- `src/ion_repo/update.py` — edit (`leave_protected_branch`, the steps that take `root`)
- `src/ion_repo/fleet.py` — check `--all` against the new behaviour
- `tests/` — the update test that starts on `develop`

## Done when
Started on `develop` in the main tree, the update leaves the main tree on `develop`, clean, and the
changes sit in `.claude/worktrees/ion-repo-update` on `chore/ion-repo-update`.
