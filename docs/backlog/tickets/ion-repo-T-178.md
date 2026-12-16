# ion-repo#T-178 · A lighter install: copier's dependencies trimmed, not fetched later
- **Type**: idea
- **Priority**: ⚪ background
- **Status**: in progress — branch chore/t178-lighter-install, since 2026-12-16
- **Opened**: 2026-10-24
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: antoine, 24 October 2026: should ion-repo download its packages bit by bit to stay light?

Measured that day: the installed tool weighs 26 MB, ion-repo itself 1.4 MB; the rest comes from
copier (pygments 5 MB, pydantic-core 5 MB, wcwidth 3.5 MB, yaml 2.8 MB, prompt_toolkit…).
`ion-repo --version` answers in 0.2 s, copier is imported only by the commands that need it, and
the heavy pieces (Playwright's Chromium, serena, context7, each stack's toolchain) are already
fetched on first use. Lazy-downloading copier was ruled out: a `ion repo new` or `ion repo update` that
fails offline, versions no longer pinned by one `uv tool install`, a slower first command.
- [x] See which of copier's dependencies ion-repo's paths actually load (`-X importtime` on
  `ion repo new`, `ion repo update`), and whether any can be dropped or made optional upstream.
- [x] Only worth doing if the gain is real (several MB or a visible install time); otherwise
  close it as measured.

Measured on 16 December 2026 (branch `chore/t178-lighter-install`, copier 9.19.1, Python 3.14):
- `-X importtime` on `ion repo new --defaults` and on `ion repo update` (template at `HEAD`): both
  load every one of copier's dependencies, `questionary`, `prompt_toolkit`, `wcwidth` and
  `pygments` included (imported at the top of `copier/_user_data.py`). None is unused, so none can
  be dropped from ion-repo's side; copier stays needed with `ION_REPO_ENGINE=ion-render`
  (questionnaire, pieces).
- Fresh install, not compiled: 27.3 MB, of which `pygments` 5.0 MB. It is the only candidate to be
  made optional upstream (two lexers, for multiline JSON and YAML questions), by a change in copier.
- Cold-cache install: 2.5 to 3.2 s. From pinned wheels, five runs each, with `pygments` 2.0 to
  2.8 s, without it 2.0 to 2.8 s: no visible gain.

Verdict: nothing to change in ion-repo; close as measured.
