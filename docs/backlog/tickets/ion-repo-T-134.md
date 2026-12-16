# ion-repo#T-134 · The reference repo's score in every release note
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: todo
- **Opened**: 2026-10-17
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: vision of 17 October 2026 (the reference repo as training ground: its score
  measured at each ion-repo release)

- [ ] `ion repo version` runs `ion repo score --json` on the reference repo (read-only, its path in a
  machine setting) and on a local copy after `ion repo fix`, and writes one line in the release
  entry, such as "Reference repo: 58 → 61, and 74 with `ion repo fix`".
- [ ] A drop stops the candidate until it is explained.

From the ion-repo score ideas of 24 October 2026:
- [ ] **P15** The reference repo's score and its potential after `ion repo fix` in every release note
  (ion-repo#T-134).
