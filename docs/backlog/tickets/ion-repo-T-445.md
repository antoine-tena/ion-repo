# ion-repo#T-445 · Say which repos of the family have something to release
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: to verify — branch feat/t182-t401-t445-fleet: done, to merge
- **Opened**: 2026-11-09
- **Effort**: S · **Owner**: — · **Due**: —
- **Release**: v0.4.14
- **Origin**: `/learn:distill` of the sessions of 2026-11-03 to 2026-11-09, the same inventory scripted three times (`e3aae8b1` 11:45, `c8fff68e` 22:58, `af7ae299` 23:12)

- [x] One command across the repos: commits ahead of `main`, last tag, license, `pypi_name`, deployment, what blocks a release.

22 December 2026: `ion repo status --releases` was already in develop (16 December). Fixed: an rc shown over its release, a stale local `main` or `develop` miscounting, the merge back of a release counted as something to release.
