# ion-repo#T-411 · Django template: export and erasure of a person's data (GDPR)
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — boxes 1-2 merged into develop (cd629ba): `privacy` app, export, erasure, registry; box 3 waits for the queue of ion-repo#T-374 (`manage.py erase_inactive_users` ready to schedule). Open: staff accounts refused by default, no default retention: to confirm with antoine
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
- [ ] The scheduled anonymisation at the end of the retention period (booking: customers seen
  long ago), on the queue of ion-repo#T-374. Score side: ion-repo#T-276.

Status of the third box (2026-12-07): the queue of ion-repo#T-374 does not exist in the template
yet, so the box stays open. Ready for it: `privacy.retention.erase_inactive_users(last_seen_before=…,
dry_run=…)` and `manage.py erase_inactive_users --older-than-days N [--dry-run]` (no default
period: a decision of each project), tested. What is left: publish that call as a scheduled job
on T-374's queue, in the same transaction rules, once the queue exists. Score side: ion-repo#T-276.
