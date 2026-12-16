# ion-repo#T-477 · No `id` or class that ad blockers hide
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-10
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: `template/.claude/rules/ion-repo/` (front rules), the charter's front checks,
  `tests/`, both references; migration no; API contract no
- **Release**: v0.6.38
- **Origin**: `/learn:distill` of 2026-12-10, a whole section missing in production on a Nuxt site
  (`d95bca9a` 15:08-15:45)

A home page section anchored `#adhesion` (French for membership) was `display: none` for visitors
with an ad blocker, with no rule of the site doing it: EasyList hides `#adhesion`, the name of a
sticky ad format. It could not be reproduced on the developer's side and cost half an hour on a
live site.

- [ ] A short list of names that filter lists hide (`adhesion`, `ad-banner`, `ad-container`…),
  taken from EasyList's generic cosmetic rules (its licence checked, a line in `sources.md`).
- [ ] The charter reports an `id`, class or anchor of that list in a front's templates.
- [ ] One line in the front rules: a block seen by some visitors only, look at ad blockers first.

## Files
- `template/.claude/rules/ion-repo/`: edit, the front rule files.
- `src/ion_repo/charter`: edit, the check.
- `tests/`: test, `id="adhesion"` reported, `id="membership"` not.

## Done when
The case above is reported by the charter before it reaches production.
