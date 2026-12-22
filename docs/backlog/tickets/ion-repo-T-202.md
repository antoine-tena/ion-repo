# ion-repo#T-202 · The roadmap as context packs: estimated, ordered, batched, budgeted
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — written and merged in ion-score's develop on 2026-12-22; waits for its next release ([the list](../releases/README.md#waits-for-ion-scores-next-release))
- **Opened**: 2026-10-25
- **Effort**: L · **Owner**: — · **Due**: —
- **Origin**: ion-repo score ideas of 24 October 2026 (Outputs and integrations, The roadmap for
  Claude), made a ticket on 25 October 2026 at antoine's request

Planned in v0.6.4, "The roadmap Claude reads without exploring": The input of v0.7.0: each gap a
context pack with its recipe and its proof, ordered by points per token, cut into batches that fit a
session.

- [x] **L18** `--for-claude`: the roadmap's context packs, token-counted, nothing decorative.
- [x] **O01** A context pack per gap: the rule (why, recipe, a passing example), the places with
  five lines around each, the repo's own passing example when one exists ("this repo already does it
  right in `x.py`"), the proof command. Claude opens nothing else.
- [x] **O02** Tokens and effort estimated per item; items ordered by points gained per token.
- [x] **O03** Dependencies between items (tests before a refactor, types before the compressor, the
  lock before the audit) give a topological order.
- [x] **O04** Batches: one rule with many places split into chunks of under an hour of session each.
- [x] **O06** Risk tags: config only, pure refactor, behaviour change, product decision (the skill
  already stops on the last).
- [x] **O07** Recipes as data for every judgment rule, so two sessions fix a gap the same way (and
  ion-repo#T-137 can turn the recipe into a converter).
- [x] **O09** `--roadmap --budget 2h`: the best set of items for one session (a knapsack on points
  and effort).
- [x] **O10** `--roadmap --json` with the packs inline: `/repo:modernize` reads one document and
  explores nothing.

State (22 December 2026): all in ion-score (`recipes/`, `context_pack.py`, `roadmap_plan.py`,
`roadmap_render.py`); `/repo:modernize` reads the JSON and falls back to the plain list with the
pinned 0.1.2. Token and minute figures are estimates, how in `docs/reference.md`. Left after the
release: raise the pin, check `ion repo score --for-claude` from ion-repo, and decide whether
`ion repo modernize run` takes the planned order and the packs (it still takes
`Report.roadmap()`).
