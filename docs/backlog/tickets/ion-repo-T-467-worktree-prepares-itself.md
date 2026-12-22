# ion-repo#T-467 · `/repo:worktree` prepares the worktree on its own
- **Type**: bug
- **Priority**: 🟡 normal
- **Status**: done on branch feat/t467-t439-worktrees, 2026-12-22, awaiting merge (command already there; fixed: concurrent fetch, offset-env.py missing from the wheel)
- **Opened**: 2026-12-08
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet low · agy gemini-4-hydrogen low
- **Touches**: `src/ion_repo/` (new `worktree` command), `plugins/repo/` (skill `worktree`, `scripts/prepare-worktree.sh`), `tests/`, both references; migration no; API contract no
- **Release**: v0.5.1
- **Origin**: annski session, a worktree without `backend/.env` made the OpenAPI hook crash; first
  written as ion-repo#T-453 on branch `docs/clones-drop-unused-diff`, never merged, that number
  since reused

Step 3 of `/repo:worktree` asks Claude to run `prepare-worktree.sh` (ignored `.env*` copied from
the main tree, JavaScript dependencies, warm caches, then the repo's `.claude/worktree-setup.sh`).
A step left to Claude gets skipped: the annski worktree had no `backend/.env`, and the contract
hook crashed on it.

- [x] Preparing runs by itself when the worktree is made, not as a step Claude may skip: an
  `ion repo worktree <branch>` command (fetch, `git worktree add --no-track`, prepare, the repo's
  setup script, prints the path) that the skill calls in one step.
- [x] Test: a worktree of a repo whose `backend/.env` is ignored by git receives it.
- [x] The skill's steps 2 and 3 become the one call; the reference documents the command.

**Decided 2026-12-08, no hook**: Claude Code's hooks docs (code.claude.com/docs/en/hooks) say a
`WorktreeCreate` hook replaces the whole creation (it must create the worktree and print its
path), never fires for a `git worktree add` run through Bash, and is ignored when a plugin
declares it ("Claude Code creates the worktree before it loads plugins"). The command it is.

## Files
- `plugins/repo/skills/worktree/SKILL.md`: edit, steps 2 and 3.
- `plugins/repo/scripts/prepare-worktree.sh`: source of truth for what preparing does; called, not
  duplicated. `plugins/kiln/scripts/prepare-worktree.sh` is the old path's forward: keep it working.
- `src/ion_repo/cli.py` and a new `src/ion_repo/worktree.py` (one command per module): edit.
- `CLAUDE.md` repo map: the new module.
- `tests/test_prepare_worktree.py`: test, new. A temp git repo with `backend/.env` in
  `.gitignore` and present in the main tree; after creation, `<worktree>/backend/.env` exists with
  the same content; `.env.example` is not copied by the ignore rule (it is tracked).
- `docs/reference.md`: edit, the skill (and the command if added).

## Done when
- Creating a worktree through `/repo:worktree` leaves no manual preparing step.
- `tests/test_prepare_worktree.py` passes; `uv run ruff check` and `ruff format --check` clean on
  changed files.
