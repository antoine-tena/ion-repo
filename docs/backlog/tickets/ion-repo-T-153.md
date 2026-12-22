# ion-repo#T-153 · `statusline.ci locale`: a French value left in generated repos
- **Type**: bug
- **Priority**: 🟡 normal
- **Status**: done on 2026-12-22 (written by 23675296, conversion tested)
- **Opened**: 2026-10-20
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: the README's recorded demo (20 October 2026) shows `git config statusline.ci locale`

ion-repo moved to English in 0.4.0, but `apply_statusline_settings` (`src/ion_repo/statusline.py`) still
writes `locale` for a CI run on the machine, read by the status line script, the session start
hook and `/repo:merge`. Write `local`, keep reading `locale` (hooks and status line are read from
the main tree by open sessions), convert existing repos in `ion repo update`.

Checked 2026-12-22: `local` is written, `locale` still read by the status line and the session
start hook, and `ion repo update` rewrites it (`apply_statusline_settings`).
