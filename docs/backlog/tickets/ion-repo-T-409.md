# ion-repo#T-409 · Django template: a `.ics` attached to a mail, with a display alarm
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t409-ics-mail, since 2026-12-07
- **Opened**: 2026-11-02
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: sonnet, medium
- **Touches**: Django template (`mailing/ics.py`, tests), no migration, no API contract, no front
- **Origin**: `studio/docs/business/fabrication/reservation.md`, "Ce qui va dans un outil Ion" (booking) · `annski/backend/events/ics.py`

A confirmation that lands in the customer's calendar: an RFC 5545 event attached
(`text/calendar; method=PUBLISH`), with a `VALARM` `ACTION:DISPLAY` reminder, a stable `UID` so an
update or a cancellation replaces it, times in UTC with the `Europe/Paris` zone. annski serves a
`.ics` per trip (`annski/backend/events/ics.py`), without alarm and never attached to a mail: a
starting point. The texts of the mails: ion-words#T-03.

- [x] `mailing/ics.py`: event, UTC times through `local_to_utc`, `VALARM` display, stable `UID`, folding and CRLF.
- [x] Attached as `text/calendar; method=PUBLISH`, sent through `mailers.default`; cancellation `METHOD:CANCEL`.
- [x] Tests `tests/test_mail_ics.py` (DTSTART in UTC, VALARM and TRIGGER, same UID on update, 75-octet folding, content type).
- [x] Rule [MAIL], changelog and template test updated.
