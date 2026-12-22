# ion-repo#T-359 · ion-repo's own engines weighed against existing tools: keep, wrap or replace
- **Type**: task
- **Priority**: 🟡 normal
- **Status**: in progress — branch docs/t359-engines-weighed, since 2026-12-22; report `docs/backlog/audit-engines-2026-12-22.md` written, left: open its proposed tickets, then merge
- **Opened**: 2026-10-26
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q5: "ion-repo must use as many tools as possible
  that use no tokens, the fastest; invent no tool: go find existing repos on GitHub"), doctrine 14

- [x] Each engine of ion-repo's own (`ion repo dev`'s process runner, `ion repo ci`'s replay, the charter's
  checks, the grid's detectors, `ion repo fix`'s converters) set against the maintained tools doing
  the same (process-compose, act, ast-grep, Semgrep, OpenRewrite…): speed, precision, licence,
  upkeep, measured.
- [ ] Kept only where ion-repo's is better or nothing exists; otherwise wrapped or replaced, one
  ticket each.
