# ion-repo#T-465 · The Django template breaks its own charter (`privacy/erase.py`, `test_jobs_heartbeat.py`)
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: todo
- **Opened**: 2026-12-08
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet low
- **Touches**: template backend (privacy, jobs tests); tests/test_template.py
- **Release**: v0.4.13
- **Origin**: emberstudio studio, `ion repo update` to v0.4.15 on 2026-12-08: the new ratchets found debt in
  files the template itself generated, so the project had to raise its budgets for code it never wrote

Render a Django project (`worker=none` and `celery`), run `charter` on it, and fix every finding in the
template's own files, first `backend/privacy/erase.py` and `backend/tests/test_jobs_heartbeat.py`
(file size, function size, constant names). Then add a test that renders the Django variants and asserts
`charter` reports nothing on generated files, so a new rule or a new template file cannot ship debt.

## Files
- `template/{% if backend == "django" %}backend{% endif %}/privacy/erase.py…` — edit
- `template/{% if backend == "django" %}backend{% endif %}/tests/test_jobs_heartbeat.py…` — edit
- `tests/test_template.py` — test (rendered project, `charter` clean)

## Done when
The new test passes on every Django variant; a project updated from it needs no budget for template code.
