# ion-repo#T-346 · "The Ion standard": the grid's public name
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t154-t346-score-output, since 2026-12-22
- **Opened**: 2026-10-26
- **Effort**: S · **Owner**: — · **Due**: before the v0.5.0 candidate
- **Origin**: antoine's answers of 26 October 2026 (Q24, Q176: "standard is the clearest"),
  decision 5

"Grid" says nothing to a stranger; "standard" says what v1.0 promises, the standard others build
on. `ion repo score` keeps its name: it scores a repo against the standard (Q113).
- [ ] Every text a user reads says "the Ion standard": READMEs, reference, `ion repo score`'s report,
  the rule pages, ROADMAP.md, the launch texts. Done here on 2026-12-22: READMEs, reference,
  `--help`, the bot's texts, skills and ROADMAPs. Left: `ion repo score`'s report and the rule
  pages, printed by ion-score (its repo), and the launch texts when they are written.
- [x] `ion repo standard [RULE-ID]`, with `ion repo grid` kept as an alias (cited by older docs and
  skills).
- [x] The code keeps `grid` (`src/ion_score/`), one line in the repo map of `CLAUDE.md` saying so.
