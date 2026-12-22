# ion-repo#T-413 · Django template: double bookings refused by the database
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: to verify — branch feat/t413-t416-django-booking-turnstile, complete, awaiting merge
- **Opened**: 2026-11-02
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: `studio/docs/business/fabrication/reservation.md`, "Ce qui va dans un outil Ion" (booking)

Two requests for the same slot, a few milliseconds apart: only the database can refuse the second.
A PostgreSQL exclusion constraint (`ExclusionConstraint` on a `tstzrange` and the resource,
`btree_gist`), and the `IntegrityError` turned into a clear refusal (409 with an error code), not
a 500. annski has no such constraint (its seats are counted under a lock): the pattern comes
from booking and serves any reservation.

Done on 2026-12-22. The constraint helpers of 16 December (`config/slots.py`,
`config/errors.py`) had no model, no migration and no PostgreSQL test. Added: the optional
`booking` app (`booking=true`, needs `podman=true`). Found on PostgreSQL 16: 86 of 400 pairs
of concurrent overlapping inserts ended in a deadlock (`40P01`, a 500) rather than an
exclusion violation; locking the resource's row first gives none. The concurrent test does
not reproduce that deadlock through the API: the lock is checked by its own test.
