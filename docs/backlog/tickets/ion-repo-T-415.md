# ion-repo#T-415 · Django template: error reporting off by default, nothing personal sent
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t415-error-reporting, since 2026-12-07
- **Opened**: 2026-11-02
- **Effort**: XS · **Owner**: — · **Due**: —
- **Session**: claude sonnet high
- **Touches**: Django template settings (backend/config); migration no; API contract no; front none
- **Origin**: adoption of annski by ion-repo, 2026-11-02 · `annski/backend/core/observability.py`

Sentry (or GlitchTip, self-hostable, same protocol) inactive while `SENTRY_DSN` is empty: no
network call; when on, no cookie, header or personal field sent. Taken from
`annski/backend/core/observability.py` into the template's settings.

- [x] `config/observability.py`: `init_error_tracking` (no DSN: `sentry_sdk.init` not called) and `scrub_event` (`before_send`)
- [x] `settings.py`: `SENTRY_DSN` (empty by default), `SENTRY_ENVIRONMENT`, `SENTRY_TRACES_SAMPLE_RATE`; `sentry-sdk[django]` dependency
- [x] Tests with expected values: `tests/test_error_reporting.py` (generated project), `test_template.py`
- [x] `[ERROR-REPORTING]` line in the generated `django.md` rules

## Files
- `template/{% if backend == "django" %}backend{% endif %}/config/observability.py` — new
- `template/{% if backend == "django" %}backend{% endif %}/config/settings.py.jinja` — edit
- `template/{% if backend == "django" %}backend{% endif %}/tests/test_error_reporting.py` — test
