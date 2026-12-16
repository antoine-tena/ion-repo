# ion-repo#T-468 · `/repo:skill` handles a repo without `docs/reference.md`: the README alone
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-08
- **Effort**: XS · **Owner**: — · **Due**: —
- **Session**: claude sonnet low · agy gemini-4-hydrogen low
- **Touches**: `plugins/repo/skills/skill/`, `plugins/repo/evals/`; migration no; API contract no
- **Release**: v0.4.13
- **Origin**: a `/repo:skill` session of 2026-11-03, stuck at the Finish step; first written as
  ion-repo#T-435 on branch `docs/ticket-skill-no-reference`, never merged, that number since reused

Step 5 of `/repo:skill` asks for the skill "in both references and the READMEs of the plugin's
repo". A small Ion tool has no `docs/reference.md`: the session stalled there, looking for a file
that does not exist.

- [ ] Step 5 says: no `docs/reference.md` (`.fr.md`) in the plugin's repo, the README(s) alone
  carry the skill; never create a reference for it.
- [ ] A test case checks the Finish step on such a repo.

## Files
- `plugins/repo/skills/skill/SKILL.md`: edit, step 5 (Finish).
- `plugins/repo/evals/skill/`: the trigger case, copied pattern (`prompt.md`, `graders/`); a
  neighbour case `plugins/repo/evals/skill-no-reference/` (or the name the folder's convention
  gives) with a repo holding a README and no `docs/reference.md`, its grader checking that no
  reference is created and the README names the skill. Not run (`claude plugin eval` only on
  request).
- `tests/test_plugins.py`: source of truth for what a case must hold; run it.
- `docs/reference.md`, `docs/reference.fr.md`: edit only if they describe step 5.

## Done when
- Step 5 states the no-reference case in one sentence.
- The new case exists and `uv run pytest tests/test_plugins.py -q` passes.
