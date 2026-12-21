# ion-repo#T-220 · A quality sheet in every release note
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-25
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: ion-repo score ideas of 24 October 2026 (Measuring ion-repo score itself), made a ticket on 25
  October 2026 at antoine's request

Planned in v0.6.14, "Precision measured on a thousand repos": A labelled corpus re-scored at every
candidate, precision and recall per rule as a release gate, new detectors in shadow first; the radar
moves on that evidence only.

- [ ] **T01** A quality sheet in each release note: scored rules, rules with a detector, median
  precision, recall on seeded faults, speed on the suite, crashes on the corpus.

Done: `quality_sheet.py` ends each drafted note with scored rules, rules with a detector and the
time to score ion-repo itself. Left: median precision, recall on seeded faults and crashes on a
corpus, printed as "not measured yet" until the labelled corpus exists (ion-score#T-30).
