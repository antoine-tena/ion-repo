# ion-repo#T-462 · Template: fast, strict tests for Django and Nuxt
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t462-template-fast-strict-tests-django, since 2026-12-07
- **Opened**: 2026-12-07
- **Effort**: L · **Owner**: — · **Due**: —
- **Session**: claude sonnet high · agy gemini-4-hydrogen high
- **Touches**: template backend django; migration no; API contract no; template fronts nuxt, vite-react, tauri; src/ion_repo/charter; .github/workflows/django.yml
- **Release**: v0.5.8
- **Origin**: antoine, 7 December 2026: carry the reference repo's test optimisations over to the
  template, measured before and after on a generated project

The reference repo (path in the global instructions, read only, never named here) sped up and
hardened its tests at the end of November. Its commits: `762d460ef` (test schema without
migrations), `d0725eecd` (pytest-randomly, pytest-rerunfailures), `a43e558da` and `757bbc599`
(Vitest: Node by default, one config), `3ee0f469d` (squawk). Take the mechanism, none of its
names, paths, table comments or data.

Measured on 7 December on a generated Django + Nuxt project (141 tests, SQLite, 16 cores under a
load of 11 to 18, so noisy): 1.4 to 2.7 s as is, 1.3 to 2.8 s with `--nomigrations`, 5.7 to 8.5 s
with `-n 4`. So pytest-xdist and `worksteal` stay out of this ticket (ion-repo#T-354), and
`--nomigrations` pays only as migrations pile up.

- [ ] **Before**: generate a Django + Nuxt project under `~/.cache` (`backend/.env` copied from
  `.env.example`, or `DJANGO_SECRET_KEY` is missing), time `pytest -q` on SQLite then on a
  throwaway PostgreSQL, machine at rest, median of 5. Delete the project afterwards.
- [ ] **Strict pytest**: pytest-timeout (`timeout = 60`, `timeout_method = "thread"`),
  pytest-randomly, pytest-rerunfailures, `--strict-markers -rR`. Markers `quarantine` and `money`
  declared. A `conftest.py` reruns only tests marked `quarantine` (2 reruns, 1 s apart), never one
  also marked `money`: a flaky money test is fixed, not retried. The `[MUTATION-TESTS]` rule says
  mutation runs keep a fixed order (`-p no:randomly`).
- [ ] **Test database without migrations**: `--nomigrations`. The tests then no longer run the
  migrations, so `django.yml` runs `manage.py migrate` on the empty database before pytest, and its
  "No missing migration" comment, which says the tests do, is corrected. The template has no data
  migration, so nothing to replay; the `[TESTS]` rule says how a project loads its reference rows
  (a session `django_db_setup` fixture) once it has one, and that a test of a migration runs
  with `--migrations`.
- [ ] **Squawk**: `charter migrations [files]`, one copy in ion-repo instead of a script per
  project. It renders each migration's PostgreSQL without a database, with the project's own
  Python (`uv run --project <backend>`), then pipes it to squawk, run by uvx at a pinned version
  as `clones.py` runs jscpd. `excluded_paths` is applied by the command: squawk ignores it on
  stdin. Pre-commit hook on changed migrations, Django projects only.
  `.squawk.toml` is generated once, then the project's (`_skip_if_exists`): the reference repo's
  excluded rules with a generic reason each, no excluded path. Two of its reasons do not hold in
  a generated project (a `lock_timeout` in the settings, migrations timed on a production copy):
  word them for what the template really does.
- [ ] **Nuxt**: the template has no test today. Vitest with a single `vitest.config.ts` and two
  projects: `unit` (Node; a spec needing a DOM starts with `// @vitest-environment jsdom`) and
  `nuxt` (`*.nuxt.spec.ts`, `@nuxt/test-utils`, jsdom), `sequence.shuffle` on both. One real test
  in each, for every backend choice; the `test` script; `test` in the front job of `ci.yml.jinja`.
- [ ] **vite-react, tauri**: already Node by default with one config; only `sequence.shuffle`
  is missing.
- [ ] **Repos already generated**: a data migration whose rows the tests read turns them red, as
  does an undeclared marker. `BREAKING CHANGE` in the commit, with an `After updating: …` line
  saying what to do. A Nuxt repo with its own Vitest setup keeps it: checked with an update on a copy.
- [ ] **After**: same measure, both written in the merge commit. An option that slows the suite
  on PostgreSQL is reported to the orchestrator before the merge, not kept silently.
- [ ] `docs/reference.md` and `.fr.md` (`charter migrations`, the hook), the CLAUDE.md map.

## Files
- `template/{% if backend == "django" %}backend{% endif %}/pyproject.toml.jinja` — edit
- `template/{% if backend == "django" %}backend{% endif %}/conftest.py` — new
- `template/.claude/rules/ion-repo/{% if backend == 'django' %}django.md{% endif %}.jinja` — edit (`[TESTS]`, `[MUTATION-TESTS]`)
- `template/.pre-commit-config.yaml.jinja` — edit
- `template/{% if backend == 'django' %}.squawk.toml{% endif %}` — new; `copier.yml` — edit (`_skip_if_exists`)
- `template/{% if frontend == "nuxt" %}frontend{% endif %}/package.json.jinja` — edit; `vitest.config.ts` and the two specs beside it — new
- `template/{% if frontend == "vite-react" %}frontend{% endif %}/vite.config.ts.jinja`, `template/{% if frontend == "tauri" %}frontend{% endif %}/vite.config.ts` — edit
- `template/.github/workflows/ci.yml.jinja`, `.github/workflows/django.yml` — edit
- `src/ion_repo/charter/cli.py` — edit; `src/ion_repo/charter/migrations.py` — new
- `src/ion_repo/quarantine.py` — source of truth (the marker's dates)
- `src/ion_repo/ledger.py` — source of truth (reads the `RERUN` lines of `-rR`)
- `src/ion_repo/clones.py` — source of truth (a tool run by uvx)
- `tests/test_template.py`, `tests/test_charter_migrations.py` (new) — test

## Done when
- A quarantined test that fails once then passes is green and listed by `-rR`; the same test also
  marked `money` stays red.
- `charter migrations`, with no database running, refuses a column type change, accepts a new
  table and every migration the template ships.
- A generated Django + Nuxt project passes its back tests with three `-p randomly` seeds, its
  front `test`, `lint` and `typecheck`.
- The before and after figures are in the merge commit.
