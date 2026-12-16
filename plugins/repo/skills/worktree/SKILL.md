---
name: worktree
description: Create a work branch in a ready-to-use git worktree. The normal way to start a branch, so as not to cross another session in the main tree.
argument-hint: "<type/branch-name>"
---

Branch asked for: `$ARGUMENTS` (`feat/…`, `fix/…`, `chore/…`, like the repo's history). Without
an argument, propose one from the task.

1. Find the root of the repo (`git rev-parse --show-toplevel` of the main tree) and its
   integration branch: the one the project's `CLAUDE.md` names, otherwise `develop` if it exists
   on `origin`, otherwise the default branch (`git symbolic-ref refs/remotes/origin/HEAD`).
2. Create and prepare the worktree in one command: `ion repo worktree <branch>` (from any tree of
   the repo, never switching the main tree's branch: fetches `origin/<integration>`, runs
   `git worktree add --no-track .claude/worktrees/<name> -b <branch> origin/<integration>` — or
   attaches `<branch>` if it already exists — ensures `.claude/worktrees/` is ignored, runs
   `prepare-worktree.sh` to copy ignored `.env*` files from the main tree, install JS
   dependencies and warm mypy/ruff caches, runs any `.claude/worktree-setup.sh`, and prints the
   worktree path).
3. Move the session into it with Claude Code's `EnterWorktree` tool (`path` = the worktree):
   the status line, the hooks and the relative paths then describe the branch being worked on,
   not the main tree's integration branch. Without that tool, or when it refuses (a subagent
   launched from the main tree: "is the repository root, not an isolated worktree"; a session opened above the repo: "the
   current directory is not in a git repository"), do not retry it, and do not report it as an error: work only in the worktree, absolute paths for files, each Bash command started with
   `cd <worktree> &&` so git and the branch guard see the branch. Give its path. Claude Code's isolation then refuses a command it cannot read
   (a variable even in a plain path, a heredoc, `cd`, a loop, `$(…)`, `git -C`, several commands chained around git): send git commands plain
   and one by one, and put the rest in a script.
