# ion-repo#T-366 · The session's place kept before compaction, a pause offered near the usage limit
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-27
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: review of similar public projects, 26 October 2026 (`tillmeier/claude-code-guardrails`'s
  compaction handoff, `asiagenawi/claude-powernap`, `wrg32786/aigent-os`)

Planned in v0.7.0, "Claude closes the gaps alone": an unattended run has to outlive a compaction
and the 5-hour window. `ion repo pause` only runs when someone asks for it.
- [x] A `PreCompact` hook writes what `ion repo pause` keeps (branch, ticket, where it stopped, next
  step) and `SessionStart` with the `compact` matcher hands it back to Claude.
- [x] Near the end of the usage window (about 90 %, or sooner when the burn rate projects the
  limit within minutes, read from what the status line already knows), Claude is told to finish
  its step and run `ion repo pause`.
- [ ] Measured before shipping: the work kept across a compaction, with and without the hook, on
  one real session.

Left (after the 22 December 2026 work, `compact_place.py` and `usage_pause.py`): the measure.
A replay on 11 past compactions of real sessions only says that the hook reads a real transcript
(30 MB in 1.4 s on a loaded machine) and what the summary held word for word: the start of the
last request in 10, the end of Claude's last message in none. It does not say what work was lost:
that needs one long session run with the hooks on, its next turns after a compaction compared
with a session without them; git's state at the time cannot be replayed. Also to check there: that
`PostToolUse` and `SessionStart` with `compact` hand their text to Claude as the hooks reference
says (tested here on payloads only).
