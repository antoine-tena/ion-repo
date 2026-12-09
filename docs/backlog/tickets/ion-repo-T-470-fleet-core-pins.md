# ion-repo#T-470 · Fleet: a site pinned to an older core, and a site leaving the fleet
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/fleet-core-pins, since 2026-12-09; all four boxes done and checked on a generated fleet, waiting for the merge
- **Opened**: 2026-12-09
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet high · agy gemini-4-hydrogen high
- **Touches**: `template/` (`core/tooling/`), `src/ion_repo/sites.py`, `.github/workflows/pnpm.yml` (tags fetched), `tests/`, both references; migration no; API contract no
- **Release**: v0.4.20
- **Origin**: https://github.com/antoine-tena/ion-repo/issues/96; decided on 2026-12-09: one git tag per core version

- [x] Each core version is tagged `core-vX.Y.Z`; a site's `core` must be the current version or a tag.
- [x] A site on an older core is built apart: `core/`, `package.json` and the lock of the tag, its
  own folder of today. The checks and budgets stay today's.
- [x] A change of `core/` no longer rechecks the sites pinned to an older version.
- [x] A site leaves the fleet: the same assembly written to a standalone folder.

## Files
- `template/` (`core/tooling/`) — edit
- `src/ion_repo/sites.py` — edit
- `tests/test_sites.py` — test

## Done when
A site pinned to a tag builds the same `dist` after `core/` changed; its exported folder builds
alone.

## Decisions (2026-12-09, written while building)
- **Tag**: `pnpm core:tag` (`core/tooling/tag.mjs`) puts a lightweight tag `core-vX.Y.Z` on HEAD; it
  refuses a dirty core, a tag already on another commit. Nothing is pushed. A `core` of a
  `site.toml` is valid when it is the current version or has its tag; the message names the tag.
- **Assembly** (`core/tooling/pins.mjs`): `git archive` of the tag (`core/`, `package.json`, lock,
  workspace file, `tsconfig.json`, `.nvmrc`), `pnpm install --frozen-lockfile` once per tag in
  `.fleet/core-vX.Y.Z/` (git-ignored, ESLint-ignored), then the site's folder of today copied in; `dist`
  is copied back. The folder is its own git repository: without it Tailwind scanned more files
  than in the fleet and the stylesheet's hash changed (checked: the pinned `dist` equals the one
  built before `core/` changed, byte for byte).
- **Checks stay today's**: `check.mjs` still reads today's `fleet.toml` and `pages.mjs` and
  measures the `dist` brought back; `--json` output unchanged (the install talks on stderr).
- **Which sites a change reaches**: the shared code and the lock no longer reach a pinned site;
  `core/tooling/` and `core/fleet.toml` still reach every site (they are the checks, today's, so
  they change a pinned site's verdict). This reads "a change of `core/`" of the ticket as the
  shared code.
- **`pnpm dev`** refuses a pinned site (a dev server cannot serve a copy being edited); build and check work.
- **Leaving**: `pnpm export:site <slug> <folder>` writes the same assembly (tag or today's core, lock, site,
  `.gitignore`, `name` of `package.json` set to the slug), without node_modules or git; the
  folder builds alone after `pnpm install` (checked).
- **CI**: `pnpm.yml` gets a `fetch_tags` input (default false); a fleet's `ci.yml` sets it.
- `site.toml`'s shape and `check --site --json`'s output are unchanged.
