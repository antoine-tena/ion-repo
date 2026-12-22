# ion-repo#T-416 · Django template: Cloudflare Turnstile that fails open
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: to verify — branch feat/t413-t416-django-booking-turnstile, complete, awaiting merge
- **Opened**: 2026-11-02
- **Effort**: XS · **Owner**: — · **Due**: —
- **Origin**: adoption of annski by ion-repo, 2026-11-02 · `annski/backend/core/captcha.py`

An anti-bot check without friction or ad tracking on public forms (contact, sign-up, booking),
active only when `TURNSTILE_SECRET_KEY` is set; a Cloudflare outage never blocks a form.
Taken from `annski/backend/core/captcha.py`.

Done on 2026-12-22. The module of 16 December answered a missing or rejected token with a
500 and did not fail open on a dropped connection or Cloudflare's `internal-error`; fixed.
No front widget: the template ships the server's check alone.
