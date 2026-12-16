# ion-repo#T-376 · `ion repo check` ran no test on emberstudio, and left a `.env` towards a stopped PostgreSQL
- **Type**: bug
- **Priority**: 🟡 normal
- **Status**: in progress — branch fix/t376-check-says-tests-not-run, since 2026-12-16
- **Opened**: 2026-10-30
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: emberstudio session `feat/auth`, 30 October 2026

To reproduce first. In a worktree of emberstudio with no `backend/.env`, `DJANGO_SECRET_KEY=…
DJANGO_DEBUG=True ion-repo check` printed seven steps (dependencies, ruff, format, mypy, ESLint,
typecheck, charter) and "All checks pass": no pytest step, though `project.md` says it runs
pytest. A `backend/.env` existed afterwards, its `DATABASE_URL` towards the compose's
PostgreSQL (port 54461), which was not started: pytest then failed on every test using the
database until `podman-compose up -d db`.
- [x] Find why pytest was skipped (missing database? missing `.env`?) and make it run, or fail
  saying why; never "All checks pass" without the tests.
- [x] A `.env` that `ion repo check` writes comes with the database it names started, or says how.

Found on 16 December 2026: pytest was not skipped by a missing database or `.env`. Since 21 October
(0f11f79), `ion repo check` runs the test suites only with `--tests`; the run above had no
`--tests`, and still ends on "All checks pass.". Decided the same day: the tests stay on request, and the
verdict without them says they were not run.
