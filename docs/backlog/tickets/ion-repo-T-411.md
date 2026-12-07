# ion-repo#T-411 · Django template: export and erasure of a person's data (GDPR)
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — boxes 1-2 merged into develop (cd629ba); box 3 done on branch feat/t374-worker-outbox-scheduler (the schedule on T-374's queue). Open: staff accounts refused by default, no default retention: to confirm with antoine
- **Opened**: 2026-11-02
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: sonnet, high
- **Touches**: Django template (new `privacy` app, `config/settings.py` one line, rules), tests; no migration, no API contract, no front
- **Origin**: adoption of annski by ion-repo, 2026-11-02 · `studio/docs/business/fabrication/reservation.md` · `annski/backend/accounts/gdpr.py`

Split decided on 2026-11-02: the code goes to the template, the rules, the audit and the record of
processing to ion-secure (ion-secure#T-05, ion-secure#T-06).
- [x] An export of everything stored about one person (JSON), and an erasure that anonymises what
  must stay (orders, invoices) instead of failing on a protected foreign key, as
  `annski/backend/accounts/gdpr.py` does.
- [x] A registry of personal fields per model, so a new field without export and anonymisation is
  seen (rule [DONNEES-PERSO] of annski).
- [x] The scheduled anonymisation at the end of the retention period (booking: customers seen
  long ago), on the queue of ion-repo#T-374. Score side: ion-repo#T-276.

Status of the third box (2026-12-07): done on branch feat/t374-worker-outbox-scheduler, with the queue
of ion-repo#T-374: the job `erase_inactive_users` of `jobs/periodic.py` runs every night at 3 a.m. in
the project's time zone, only when `DJANGO_PRIVACY_RETENTION_DAYS` is set (no default: unset or `0`,
the job is not registered, and a stored one is removed at the next start of `run_scheduler`).
Tested: registered only when the setting is set, anonymises the accounts unused for that long and
keeps the others, does nothing when the setting was unset since. Open for antoine: staff accounts
refused by default, and the absence of a default retention. Score side: ion-repo#T-276.
