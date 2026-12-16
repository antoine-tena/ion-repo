# ion-repo#T-446 · The lint hook reports only the final state of a change
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch fix/t446-lint-hook-final-state, since 2026-12-16
- **Opened**: 2026-11-09
- **Effort**: S · **Owner**: — · **Due**: —
- **Release**: v0.5.7
- **Origin**: `/learn:distill` of the sessions of 2026-11-03 to 2026-11-09, `ad19a4c6` 15:02, `11136d12` 15:41, `87254b65` 16:13

- [ ] The post-edit lint fires between two edits of one change (an import added, its use next): false errors more than 15 times in a week.
- [ ] Report at the end of the turn, or leave out unused-import and undefined-name findings after a single edit.
