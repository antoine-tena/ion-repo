# ion-repo#T-390 · `/repo:token` leaves ion-repo for ion-secure
- **Type**: task
- **Priority**: 🟠 important
- **Status**: blocked — waiting for ion-secure#T-01 and ion-repo#T-418
- **Opened**: 2026-10-30
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: ion-repo#T-387. ⚠ breaking: a skill's name; a forward from the old one

- [ ] Remove the skill, and update what cites it: `/repo:release`, the generated `pypi.yml`,
  `docs/reference.md`.
- [ ] Read `security.md` in full and confirm it stays. ion-repo#T-387 first moved it to ion-secure, but its one
  heading is "Browser security" and it has 18 lines: it looks like a code rule.
