# ion-repo#T-441 · A worktree already used by another session is refused or redirected
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t441-worktree-in-use, since 2026-12-16
- **Opened**: 2026-11-09
- **Effort**: S · **Owner**: — · **Due**: —
- **Release**: v0.5.14
- **Origin**: `/learn:distill` of the sessions of 2026-11-03 to 2026-11-09, three collisions (`6c14839b` 23:02, `d0318e7e` 21:44, `d92265f7` 21:45), two sessions building the same sync (`4d0974cc` 11:21)

- [ ] Entering a worktree where a live session works says so and proposes a new worktree from that branch.
- [ ] `/repo:prompt` checks that no open session or prompt already covers the same work.
