---
name: cleanup
description: Remove the worktrees and local branches already merged into the integration branch, and the leftovers (agent worktrees, orphan directories). Use when the user asks to clean up worktrees or branches.
---

From the root of the repo, never switching the branch of the main tree:

1. Run `ion repo cleanup --dry-run --json` to classify every worktree (including CI worktrees under
   `~/.cache/ion-repo/ci/` or `~/.cache/kiln/ci/`) and every leftover local branch into `safe`
   (merged, clean, pushed), `review` (not merged, no blocker), or `protected` (dirty, unpushed
   commits, locked, just created, current, in use by a session, or an open pull request), with the
   disk space each one frees.
2. Show a table: item (worktree path or branch), status, reasons, disk space (`bytes`), last commit.
   For `review` items, ask what to do with them (finish, keep, or remove separately).
3. **Ask for confirmation**, then run `ion repo cleanup --json` to remove only the `safe` ones
   (it keeps what it removed so `ion repo cleanup --undo` can restore it). Never delete a remote
   branch or force-remove a non-`safe` worktree without explicit agreement.
4. Worktrees the user picks one by one ("delete those"): `ion repo worktree` shows them all with their verdict, `ion repo worktree --delete <branch…>` removes the chosen ones and keeps uncommitted work and unmerged commits.
5. Report in the `repo` plugin's `debrief` format (`output-styles/debrief.md`), noting `ion repo cleanup --undo` if anything was removed.
