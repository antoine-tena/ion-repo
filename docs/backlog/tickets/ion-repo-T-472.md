# ion-repo#T-472 · A piece's questions can be answered, not only defaulted
- **Type**: feature
- **Priority**: 🟠 important
- **Status**: todo
- **Opened**: 2026-12-10
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: sonnet, medium
- **Touches**: `src/ion_repo/pieces.py`, the `set` command, `new` (questions asked when a terminal is there); migration no; API contract no; docs `reference.md` ("Pieces of other Ion tools")
- **Release**: v0.4.15
- **Origin**: planning of `ion-blocks` (`~/code/Ion/blocks-idee.md`, 2026-12-10): its sign-in brick has options (TOTP, passkeys, invitation…) that must be the piece's own questions

Today a piece's questions (`reboot_at`, `behind_cloudflare` in ion-host) always take their
default: `_lay_piece` and `_update_piece` run Copier with `defaults=True`, and `ion repo set`
only sets ion-repo's own answers. Nothing lets a project answer them.

- [ ] `ion repo set <tool>.<question>=<value>` (e.g. `ion-host.behind_cloudflare=true`) writes the
  answer into `.copier-answers.<tool>.yml` and reruns that piece's update, validated by the piece's
  own `validator` (a refused value leaves the file as it was).
- [ ] `ion repo new`, at a terminal, asks the questions of each piece it brings after its own
  (`--defaults` and no terminal: defaults, as now); `--data <tool>.<question>=…` answers them
  without asking.
- [ ] `ion repo update` keeps the answers set (`skip_answered` already); a new question of the
  piece takes its default and is named in the update's note.
- [ ] Tests: set then update keeps the value; a value the validator refuses is rejected; an
  unknown question or tool is an error naming the piece's questions.
- [ ] Tried in `ion-repo-sandbox` with ion-host's piece (`behind_cloudflare=true` reaches the
  Caddyfile).
