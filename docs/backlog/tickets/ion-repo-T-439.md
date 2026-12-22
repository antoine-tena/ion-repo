# ion-repo#T-439 · See and merge several worktrees at once
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: done on branch feat/t467-t439-worktrees, 2026-12-22, awaiting merge (`ion repo worktree`, `--merge`, `--delete`)
- **Opened**: 2026-11-09
- **Effort**: S · **Owner**: — · **Due**: —
- **Release**: v0.6.3
- **Origin**: `/learn:distill` of the sessions of 2026-11-03 to 2026-11-09, six requests with a table rebuilt by hand (`23395c39` 19:40, `b1e53646` 13:04, `2d6ab461` 08:10, `d0318e7e` 18:55)

- [x] A command (not `git -C`, which an isolated session refuses; one session exported each tree to `/tmp` to compare): per worktree, commits ahead, uncommitted files, server, last activity, verdict.
- [x] `/repo:merge` or `/repo:cleanup` takes the chosen batch: merge these, delete those, leave the rest.
- [x] Nothing is ever said clean without a real `git status`: file dates gave a wrong table.
