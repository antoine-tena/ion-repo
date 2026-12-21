# ion-repo#T-76 · `ion repo ci --fix`: a red CI made green by Claude Code, locally
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-16
- **Effort**: M · **Owner**: @antoine-tena · **Due**: —
- **Origin**: growth review, 16 October 2026; builds on `ion repo ci`

- [x] Reads the failed job (GitHub logs or local replay), runs headless Claude Code on a work
  branch with the failure as the prompt, replays the job until green or the budget is spent.
- [x] Never touches a test to make it pass without saying so in the commit message.

Done: local replay only (GitHub logs not read), `ion_repo/ci/fix.py`, tested with a fake `claude`;
never run with the real one.
