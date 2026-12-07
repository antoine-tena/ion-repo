# ion-repo#T-374 · Out-of-request work for a project without Celery: [OUT-OF-REQUEST], [OUTBOX], [IDEMPOTENCY]
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t374-worker-outbox-scheduler, since 2026-12-07; the four boxes are done, ready to merge (the orchestrator closes it after the merge)
- **Opened**: 2026-10-30
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: sonnet, high
- **Touches**: Django template (new `jobs` app, migration yes: `jobs/0001`, `config/settings.py`, `pyproject.toml`, `mailing/deferred.py`, `charter.toml`), `copier.yml` (new answer `worker`), compose and VPS stack (a `scheduler` service), `deploy-remote.sh`, `django.md` rules, docs, tests; no API contract, no front
- **Origin**: emberstudio session `feat/auth` (accounts copied from annski), 30 October 2026

`django.md` loads [OUT-OF-REQUEST], [OUTBOX], [RETRIES], [ASYNC-HEALTH] and [IDEMPOTENCY] on
every Django repo, and they assume Celery, Redis and an `OutboxEvent` table. emberstudio
(`medium`) has none of them: its account mails (invitation, password reset) could only leave in a
`threading.Thread`, outside any rule, and [IDEMPOTENCY] stayed unapplied. An agent then either
breaks the rule silently or builds a whole Celery stack for three mails.
- [x] The rules say what a repo without a worker does: a size or a setting (`kiln set
  worker=celery|none`) chooses between the Outbox chain and a lighter path (a mail sent after
  `transaction.on_commit`, a thread for a mail whose timing would reveal an account), written
  as a rule with its limits.
- [x] [IDEMPOTENCY] says which routes need it when there is no shared cache (payments,
  creations), instead of "every mutation".
- [x] The Django template offers that path, so the first mail of a project is not improvised.
- [x] Scheduled work on that same queue (completed 2026-11-02, adoption of annski and booking's
  spec `studio/docs/business/fabrication/reservation.md`): the day-before reminder, the
  anonymisation at the end of retention (ion-repo#T-411). annski's way: tasks published in the
  Outbox inside the caller's transaction (`annski/backend/core/queue.py`), an APScheduler whose
  jobs live in PostgreSQL (`annski/backend/core/scheduler_jobstore.py`), and a heartbeat that the
  container probe reads, so a frozen scheduler is restarted (`annski/backend/core/heartbeat.py`,
  `annski/backend/core/scheduler_health.py`).

Done (2026-12-07): answer `worker` (`none`, the default below a large project, or `celery`, the default
of a large one: the template ships no Celery, the rules of a large project always described it;
`ion repo set worker=…`). `none`: `mailing.deferred.send_after_commit`, and the `jobs` app (Outbox
published in the caller's transaction, APScheduler with the jobs in the project's database,
heartbeat file read by `manage.py scheduler_health`, the `scheduler` container of `compose.yaml` and
of the VPS stack, recreated with the backend by the switch, a registry of day-before reminders, the
nightly erasure of inactive accounts once `DJANGO_PRIVACY_RETENTION_DAYS` is set). The rules say
both paths with their limits, and which routes need `Idempotency-Key` without a shared cache.
Limits kept: one scheduler process (no lock, annski's Redis lock has no counterpart), no
`Idempotency-Key` implementation (the rule only, the table is the project's).
