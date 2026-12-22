# ion-repo#T-206 · The roadmap where the team works: issues, good first issues, other agents
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — written and merged in ion-score's develop on 2026-12-22; waits for its next release ([the list](../releases/README.md#waits-for-ion-scores-next-release))
- **Opened**: 2026-10-25
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: ion-repo score ideas of 24 October 2026 (The roadmap for Claude), made a ticket on 25
  October 2026 at antoine's request

Planned in v0.7.2, "Claude in the team's flow": A red CI made green on the machine, the roadmap as
issues and good first issues, a summary a human reads in their language, a file other agents can
read too.

- [x] **O13** The roadmap as GitHub or GitLab issues (`--write-issues`, labelled by rule), not only
  backlog tickets.
- [x] **O14** Good first issues from the roadmap on open-source repos: small, well-placed items
  tagged for `/repo:good-first-issues`.
- [x] **O15** A one-line summary per item for the human, in the user's language when Claude speaks
  to them.
- [x] **O16** A roadmap file other agents can read too (AGENTS.md style), with ion-repo#T-357 (every
  agent, decision 26 of 26 October).

State (22 December 2026): `--write-issues` tested with stubbed `gh` and `glab` only, never against
a forge (`glab` is not installed here: its `api` calls are unproven). The agents file is
`docs/roadmap-agents.md` (`--write-agents`); ion-repo#T-357 will name it from `AGENTS.md`.
Left after the release: raise the pin, then one real run on a test repo (the user's yes).
