# ion-repo#T-487 · A folder moved under open sessions: what has to follow it
- **Type**: idea
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-22
- **Effort**: M · **Owner**: — · **Due**: —
- **Release**: v0.6.6
- **Origin**: split from ion-repo#T-385 (the Ion family moved by hand on 2026-10-31)

Moving a repo or a folder of repos breaks what refers to its path; no command does it. `ion repo
session move` (ion-repo#T-385) files one session and makes no symlink between project folders (one
would make a session appear twice, and `ion learn digest <id>` refuse it as ambiguous).

- [ ] Learned on 2026-10-31: a folder moved under open sessions also needs
  its worktrees repaired (`git worktree repair`), editable tools reinstalled, `.venv` dropped, the
  paths in `~/.claude` rewritten, a forward left at the old path. A symlink between project folders
  makes one session appear twice: `ion learn digest <id>` then refuses it as ambiguous.
