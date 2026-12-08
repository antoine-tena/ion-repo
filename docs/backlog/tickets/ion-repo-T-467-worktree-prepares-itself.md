# ion-repo#T-467 · `/repo:worktree` prepares the worktree on its own
- **Type**: bug
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-08
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet low · agy gemini-4-hydrogen low
- **Touches**: `plugins/repo/` (skill `worktree`, `scripts/prepare-worktree.sh`, maybe `hooks/hooks.json`), `tests/`, both references; migration no; API contract no
- **Release**: v0.5.1
- **Origin**: annski session, a worktree without `backend/.env` made the OpenAPI hook crash; first
  written as ion-repo#T-453 on branch `docs/clones-drop-unused-diff`, never merged, that number
  since reused

Step 3 of `/repo:worktree` asks Claude to run `prepare-worktree.sh` (ignored `.env*` copied from
the main tree, JavaScript dependencies, warm caches, then the repo's `.claude/worktree-setup.sh`).
A step left to Claude gets skipped: the annski worktree had no `backend/.env`, and the contract
hook crashed on it.

- [ ] Preparing runs by itself when the worktree is made, not as a step Claude may skip: either an
  `ion repo worktree <branch>` command (fetch, `git worktree add --no-track`, prepare, setup
  script) that the skill calls, or a `WorktreeCreate` hook in `plugins/repo/hooks/hooks.json`.
- [ ] Test: a worktree of a repo whose `backend/.env` is ignored by git receives it.
- [ ] The skill's step 3 goes away or shrinks to the one call; both references say how a worktree
  gets prepared.

**Question for the planner**: a Claude Code `WorktreeCreate` hook replaces the whole creation
(it must create the worktree and print its path) and fires only for Claude Code's own worktrees
(`EnterWorktree`, `--worktree`), not for `git worktree add`: check this in the hooks docs first.
If so, the command is the simpler path; say which before coding.

## Files
- `plugins/repo/skills/worktree/SKILL.md`: edit, steps 2 and 3.
- `plugins/repo/scripts/prepare-worktree.sh`: source of truth for what preparing does; called, not
  duplicated. `plugins/kiln/scripts/prepare-worktree.sh` is the old path's forward: keep it working.
- `src/ion_repo/cli.py` (+ a new module, one command per module) if the command path is chosen.
- `plugins/repo/hooks/hooks.json` if the hook path is chosen.
- `tests/test_prepare_worktree.py`: test, new. A temp git repo with `backend/.env` in
  `.gitignore` and present in the main tree; after creation, `<worktree>/backend/.env` exists with
  the same content; `.env.example` is not copied by the ignore rule (it is tracked).
- `docs/reference.md`, `docs/reference.fr.md`: edit, the skill (and the command if added).

## Done when
- Creating a worktree through `/repo:worktree` leaves no manual preparing step.
- `tests/test_prepare_worktree.py` passes; `uv run ruff check` and `ruff format --check` clean on
  changed files.
