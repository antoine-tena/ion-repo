# ion-repo#T-428 · The `repo` plugin's hooks run in its mod, no Python per tool call
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-11-03
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: session of 3 November 2026, after ion-repo#T-427 was dropped: the events of Claude
  Code 2.1.311's mods go well beyond `ui.render` (`tool.check`, `tool.call`, `prompt.submit`,
  `prompt.context`, `session.start`, `skill.prompt`…)

Every Bash call starts two Python processes (`branch_guard.py`, `rtk.py`), every Edit or Write
one (`protect_files.py`). The `repo` plugin's mod (`plugins/repo/hooks/chat.tsx`) already runs
inside Claude Code: a `tool.check` there costs no process at all. The other Ion tools have no
hooks; only `repo` is concerned.
- [x] Found first, with a throwaway mod and `claude plugin test`: what a mod may do. Read files
  and git state, start a process (`rtk`, `ruff`), rewrite a tool's input as `rtk.py` does, deny
  with a reason Claude reads, add context at `session.start` / `prompt.submit`
  (`docs/claude-code-mods.md`, 2026-12-22).
- [ ] The branch guard and `protect_files` moved into the mod first, measured before and after on the
  same machine; then rtk. rtk alone was tried (`perf/t428-mod-hooks`, bea859d3) and left out: since
  ion-repo#T-183 guard and rtk share one Python process, so it saved none; and a mod's `tool.call` runs
  before `PreToolUse`, so the guard would read `rtk git commit` and `rtk git add -A`, which it does not
  recognise. Not worth it once measured: this box goes to `rejected.md` with why.
- [ ] The context hooks (`session_start`, `reminders`, `others`, `paused`, `place`,
  `first_prompt`) moved too only if the mod reads what they read and it is faster.
- [ ] Left as they are: `check_file.py` unless a mod can start `ruff`, the status line (no mod
  component draws it).
- [ ] The old script paths stay as relays: open sessions call the hooks in the main tree, and
  `tests/test_plugins.py` checks them. The reference and the repo map in `CLAUDE.md`
  updated in the same branch.
- [x] What the boxes find about the mod API kept in one reference page of the repo
  (`docs/claude-code-mods.md`).
