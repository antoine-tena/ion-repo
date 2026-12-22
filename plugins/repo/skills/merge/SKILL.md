---
name: merge
description: Finishes work: fast linters on changed files, new duplicated code judged, merge into develop, push, delete branch and worktree, update the repo's plugin. No CI. Use at end of work or when asked to merge.
argument-hint: "[branch…]"
---

Branch: `$ARGUMENTS`, else current. Integration branch: per project `CLAUDE.md`, else `develop` if it exists, else `origin`'s default. Direct merge, no PR or approval ([NO-COMMIT-ON-MAIN]); an open PR turns "Merged" at step 4's push. Talk in the user's language.

Several branches, or "merge these worktrees": `ion repo worktree` shows each one (commits ahead, uncommitted files, server, last activity, verdict); give its table and let the user choose, never your own batch. Step 1 for each chosen branch in its worktree, then `ion repo worktree --merge <branch…>` in place of steps 2 to 5, with those that passed: it merges, pushes and removes what is free, and names each branch left with its reason. Then steps 6 and 7.

1. `git status --porcelain` must be empty, else stop and say so. Run `/repo:review <branch>`: pushed commits are public for good. Its tidying happens before merge; what it leaves to the user: tell them, wait for their decision.
   Fast linters in the branch's worktree, only on changed files (`git diff --name-only --diff-filter=d <integration>...<branch>`): `ruff check` and `ruff format --check` on Python, `eslint` on JS/TS/Vue, the like for other languages (ion-repo: `uv run ruff check <files>`, `uv run ruff format --check <files>`). No type checker, test, `ion repo check` or `ion repo ci`: the release runs them. No such file: run nothing. Failure: fix on the branch, never merge red.
   On a `chore/modernize-*` branch, also `ion repo modernize guard`: the files its commits touched beyond their rule's places and tests. For each, say why the fix needs it, or take it out in a commit.
   Then `ion repo clones` in the worktree: the duplicated code the branch brought, `copy ← original`, found without Claude (jscpd). Judge each line, the original read first: reuse it (call it instead of the copy), adapt it to serve both, or keep the copy (the two will diverge, a test's or data's repetition). Each difference between the two copies is checked first: when nothing depends on it (callers, tests, API contract), drop it instead of making it a parameter (a separator `' '` or `'; '` nobody reads is not an option worth keeping). A reuse or an adaptation is a commit on the branch, linters run again on what it touched; a kept copy is named in the debrief with why. Never blocks the merge.
2. If moved into the worktree (`EnterWorktree`), leave it now with `ExitWorktree` (`action: "keep"`): an isolated session refuses to merge from the main tree. Then `git pull --ff-only origin <integration>`, then `git merge --no-ff <branch> -m "Merge branch '<branch>' into <integration>"`, from the main tree if on the integration branch, else `git -C` on a worktree that is. Never switch the main tree's branch under another session.
3. Conflict: stop, show files, propose a resolution.
4. `git push origin <integration>`.
5. Delete worktree and branches now, only if both hold, else delete nothing and say which failed and why:
   - `git fetch -q origin`, then `git merge-base --is-ancestor <branch> origin/<integration>` succeeds;
   - `git -C <wt> status --porcelain` empty.
   Then `(cd <wt> && ion repo dev stop)` to stop any dev server started from that worktree, `cd <main-tree>` (first worktree of `git worktree list --porcelain`) so the shell leaves `<wt>` before it is deleted, and from the main tree: `git worktree remove <wt>` (never `--force`), `git branch -d <branch>` (never `-D`), and if on GitHub (`git ls-remote --heads origin <branch>`) `git push origin --delete <branch>`.
6. Repo ships a plugin (`.claude-plugin/marketplace.json` at root; ion-repo and every family tool; test it with `[ -e .claude-plugin/marketplace.json ] && echo plugin || echo none`, never `ls`, whose exit 2 on an absent file reads as a failed step): update the installed copy, else a just-merged skill stays `Unknown command` in new sessions. For each `<plugin>` listed, under catalog `name` `<market>` (`<tool>@<tool>` for a family tool):
   - `claude plugin list --json`: entries with `id` `<plugin>@<market>`. None: not installed, do nothing.
   - Once, after step 4's push (a GitHub marketplace reclones): `claude plugin marketplace update <market>`.
   - `claude plugin update <plugin>@<market> --scope <scope>` for each scope found, only those: `user` from anywhere; `project`, `local` from the main tree if the entry's `projectPath` is this repo (`cd <projectPath> && …`). Another repo's `projectPath`: leave it.
   - Tell the user to restart Claude Code: plugins load at launch.
   Local-folder plugin (`readFromFolder`, ion-repo here): same commands, harmless if version unchanged.
7. No CI: it runs only on the release branch (`/repo:release`). Report in the `repo` plugin's `debrief` format (`output-styles/debrief.md`). Suggest `/clear` under its **◆ Blocked**, in one line, only after a long session or before an unrelated subject; otherwise say nothing of it.
