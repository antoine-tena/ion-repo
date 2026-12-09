# ion-repo#T-469 · Fleet template: one repo for many Astro sites, each one checked
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/fleet-template, since 2026-12-09
- **Opened**: 2026-12-09
- **Effort**: L · **Owner**: — · **Due**: —
- **Session**: claude sonnet high · agy gemini-4-hydrogen high
- **Touches**: `copier.yml`, `template/`, `src/ion_repo/` (stack, check, sites, new, settings, cli), `tests/`, both references; migration no; API contract no
- **Release**: v0.4.20
- **Origin**: https://github.com/antoine-tena/ion-repo/issues/96 and its review comment

`ion repo new <name> --fleet` creates `core/` (shared code, `fleet.toml`, build and checks) and
`sites/<slug>/` (`site.toml`: slug, formula, case, languages, core, studio). The closed sets and
the page weight budgets are the fleet's (`core/fleet.toml`), never ion-repo's. No `site add`
command: ion-repo ships the empty skeleton `core/templates/site/`.

- [ ] Template and the `fleet` answer.
- [ ] Per-site checks in `core/tooling/`: site.toml, `astro check`, build, page weight by formula,
  no tracker, every page in every declared language.
- [ ] `ion repo check`: the sites the branch changed, all with `--all`; a change of `core/` or of
  the lock reaches every site. `--site <slug> [--json]` for `ion maintain check`.
- [ ] Rules, CLAUDE.md, CI, docs in both languages.

## Files
- `copier.yml`, `template/` — edit
- `src/ion_repo/stack.py`, `check.py`, `sites.py` (new), `new.py`, `cli.py`, `settings.py` — edit
- `tests/test_sites.py` (new), `tests/test_template.py` — test

## Done when
A generated fleet with one site from the skeleton passes `ion repo check --all`; an over-budget
page, an external script and a missing language each fail with the page named.
