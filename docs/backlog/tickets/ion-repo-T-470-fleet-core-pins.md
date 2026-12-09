# ion-repo#T-470 · Fleet: a site pinned to an older core, and a site leaving the fleet
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: blocked — waiting for ion-repo#T-469
- **Opened**: 2026-12-09
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet high · agy gemini-4-hydrogen high
- **Touches**: `template/` (`core/tooling/`), `src/ion_repo/sites.py`, `.github/workflows/pnpm.yml` (tags fetched), `tests/`, both references; migration no; API contract no
- **Release**: v0.4.20
- **Origin**: https://github.com/antoine-tena/ion-repo/issues/96; decided on 2026-12-09: one git tag per core version

- [ ] Each core version is tagged `core-vX.Y.Z`; a site's `core` must be the current version or a tag.
- [ ] A site on an older core is built apart: `core/`, `package.json` and the lock of the tag, its
  own folder of today. The checks and budgets stay today's.
- [ ] A change of `core/` no longer rechecks the sites pinned to an older version.
- [ ] A site leaves the fleet: the same assembly written to a standalone folder.

## Files
- `template/` (`core/tooling/`) — edit
- `src/ion_repo/sites.py` — edit
- `tests/test_sites.py` — test

## Done when
A site pinned to a tag builds the same `dist` after `core/` changed; its exported folder builds
alone.
