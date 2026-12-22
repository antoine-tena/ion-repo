# ion-repo#T-45 · Update reminders at the pace you choose
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — the pace and the silent releases merged on 2026-12-22; left: the two open boxes
- **Opened**: 2026-10-16
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: antoine, 16 October 2026

Asking at every release annoys; letting users skip releases is worse in 0.x (each patch can
break, skipped conversions pile up). So space the question, never the updates.
- [x] `ion repo set update-reminders=each|daily|weekly` (machine setting, default `weekly`: ion-repo
  ships a release every two days, antoine's call of 17 October 2026); when accepted, the repo
  goes to the latest release in one step, with one short note per release crossed, breaking
  changes first.
- [ ] A release that changes nothing for this repo (its stack untouched, plugins only) is
  applied without a question at the next `ion repo update`, never counted as a reminder.
  Done for a release that leaves `template/`, `copier.yml` and `macros.jinja` as they are and
  announces nothing breaking nor after updating (`changes_template`, `session_start.py`); left: a
  release that only changes another stack's files still asks.
- [ ] From 1.0 (strict semver): `update-level=patch|minor|all` to follow only some releases.
