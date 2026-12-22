# ion-repo#T-192 · The score in Claude Code's session, context files under a budget
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — K17 done, AI05 in ion-score's develop since 2026-12-22; waits for its next release ([the list](../releases/README.md#waits-for-ion-scores-next-release))
- **Opened**: 2026-10-25
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: ion-repo score ideas of 24 October 2026 (Nothing to do, AI-assisted development), made a
  ticket on 25 October 2026 at antoine's request

Planned in v0.5.7, "Claude pays less per session": Context length is the cost (measured on 22
October): skills that run one ion-repo command, a ladder before writing code, context files kept under a
budget, the score shown without Claude asking for it.

Rule notation: the detector's rung (`L0` to `L7`; `≈` when Claude confirms), `fix S` when a
converter closes the gap or `fix J` when it takes judgment, then the radar level it enters at. Each
rule ships with its passing and failing examples.

- [x] **K17** Claude Code does the work: the plugin's session start shows the score in one line
  (cached), the status line shows it, the edit hook keeps it. The user only reads.
- [ ] **AI05** `CONTEXT-BUDGET`: CLAUDE.md, the rules it loads and the skills' descriptions under a
  token budget (context length is the cost, measured on 22 October 2026). L1 · ratchet · trial.
  Written in ion-score (`CONTEXT-BUDGET`, trial, shown as advice to a repo worked with an agent):
  a `CLAUDE.md` with its imports under 200 lines and everything loaded at launch within 40,000
  characters ([memory](https://code.claude.com/docs/en/memory), applied to the sum, a choice of
  ours), skills' descriptions within 2,000 tokens, 1% of a 200K window
  ([skills](https://code.claude.com/docs/en/skills)). On ion-repo, 22 December 2026: passes (43
  lines, 11,882 characters, no rule without `paths`, 61 tokens for its own skill). Plugins a repo
  ships are not counted: `repo`'s descriptions alone are about 1,737 tokens, so with another
  plugin a session passes the listing's budget.
  Left: the release of ion-score, then `uv run python scripts/standard_pages.py` here.
