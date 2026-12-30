---
name: document
description: Bring a whole repo's documentation up to date - README, repo map, stale or misleading comments - proven by an install from scratch that follows the README. Use when asked to update the docs or README, clean up comments, or says the docs no longer match the code.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Last pass of the refactor order (safeguard, prune, dedupe, split, tidy, tighten,
document): the code has stopped moving, so the docs are written once. Documents and comments
only: no line of code changes, and a docstring read at run time (the `--help` text) counts as
code: report it, do not edit it. The scope limits the comments and docstrings; the README and the
repo map are whole-repo whatever it is. Files ion-repo generated (`.claude/rules/ion-repo/`, a
README left as the template wrote it) are not edited: an error in them goes to `/repo:report`.

## 1. Ready

- The working tree is clean. Branch `refactor/document-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results.

## 2. Install from scratch, to see what is wrong

Clone the repo (`git clone --branch <branch> <path>`: the local branch, else you test the old
README) into a new empty folder under `~/.cache` (never `/tmp`, in RAM), with `HOME` and
`UV_TOOL_DIR` pointed inside it so that a global install touches nothing, and follow the README to the letter, step by step, as someone who has seen nothing: prerequisites, install,
configuration, run, test. Note each step that fails, is missing, asks for something unsaid or
needs a file the clone lacks. This is the list of what the README gets wrong.

## 3. Inventory

- **README** (and its translations): commands, versions, ports and environment names against the
  real ones; a missing section a newcomer needs; what it promises that the
  code no longer does.
- **Repo map** (the project's `CLAUDE.md` or its equivalent): each folder, domain and entry point
  against the tree; the places that moved in the earlier passes.
- **Comments**: ones that describe code that is gone, name a ticket, a person or a moment, repeat
  what the line says, or contradict it; commented-out code; old `TODO`s. A comment that says why
  stays. Public functions and modules with no docstring where the project writes them.
- **Other docs** (`docs/`, API reference, changelog): the same check, quickly.

## 4. Plan, approved before any change

The user must understand it without knowing the code: the sections of the README to rewrite, the
repo map lines to fix, the comments to delete or rewrite (counted by file, a few quoted), what is
left. Stop for the user's yes (a subagent that cannot ask writes the plan in its report and stops, unless its orchestrator approved it).

## 5. Write

One group at a time, one commit each (`docs: …`). A comment is deleted before it is rewritten:
a line the code already says needs no comment. The README says what the install really needs,
in the order it happens. After each commit, `git diff` shows only documents and comments: a line
of code in it is a mistake, undone.

## 6. Done when

- The install of step 2, run again from a new clone, works by following the README alone, with no
  step to guess.
- The repo map names every folder and entry point of the tree.
- Tests, type check, lint and build give what they gave in step 1.

Then `/repo:merge`, with the steps that failed before and now pass, and what was noted on the way
as next steps.
