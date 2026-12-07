# ion-repo#T-417 · One file for the stack's versions, checked in pre-commit and CI
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t417-versions-check, since 2026-12-07
- **Opened**: 2026-11-02
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: sonnet, medium
- **Touches**: `charter` engine (new ban), template (`docs/versions.md`, `charter.toml`, pre-commit), docs; no Django template settings, no migration, no API contract, no front
- **Origin**: adoption of annski by ion-repo, 2026-11-02 · `annski/scripts/ci/check_versions.py`

annski writes every version of its stack (Python, Node, PostgreSQL, Redis, images) in
`annski/docs/exploitation/versions.md`, and `annski/scripts/ci/check_versions.py` fails when a
Containerfile, the compose files, CI or `engines` drift from it. A charter check of the same kind
for every generated repo. Score side: ion-repo#T-210.

- [x] Template: `docs/versions.md` lists the stack's versions (Python, Node.js, PostgreSQL, Redis) in every generated repo.
- [x] Charter ban `stack-versions` [VERSIONS]: Containerfiles, compose files, CI workflows, `.nvmrc`, `.python-version` and `package.json` `engines` agree with each other and with the file.
- [x] Run in pre-commit (`charter versions`) and in CI (the `charter` job, full check).
- [x] Tests: drift detected, clean passes; docs and repo map updated.
