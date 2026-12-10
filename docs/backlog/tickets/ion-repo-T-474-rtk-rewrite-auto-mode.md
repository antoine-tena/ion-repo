# ion-repo#T-474 · The `rtk` rewrite leaves auto mode without a verdict
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: in progress — branch fix/t474-rtk-rewrite-leaves-auto-mode, since 2026-12-10
- **Opened**: 2026-12-10
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: `plugins/repo/hooks/rtk.py`, `tests/test_rtk_hook.py`; migration no; API contract no
- **Release**: v0.5.1
- **Origin**: `/learn:distill` of 2026-12-10, 43 refused calls in the 200 biggest sessions since
  2026-11-09 (`da53def9` 15:13, 21:23)

In auto mode, Bash calls came back with "The server-side auto mode classifier gave no verdict": "a
hook changed this call's input after auto mode reviewed it" (30 times), and for the other calls
of the same answer "another call in this response was changed" (13 times). Nothing ran, so each
call had to be sent again. Probable cause, to reproduce before any fix: `rtk.py` returns
`updatedInput`.

- [ ] Reproduced in a session in auto mode, and `rtk.py` shown to be the hook that causes it (or
  another one named).
- [x] The hook no longer rewrites where the rewrite costs the verdict (for instance on the
  `permission_mode` it receives); elsewhere it keeps condensing.
- [x] A test per mode.

Evidence of 2026-12-10 (transcripts of the three accounts, not a live reproduction: the session
that fixed it ran in `bypassPermissions`):
- `da53def9` 15:13 and 21:10: the call's `hook_success` attachment names `hooks/rtk.py`, and the
  refusal quotes word for word the `updatedInput` it printed.
- All 167 "a hook changed this call's input" refusals follow an `rtk.py` rewrite. They were in
  auto mode (100), plan mode (1) or subagents; none in `bypassPermissions` (28,535 rewrites).
- Most rewrites in auto mode got through (4,700 against 100 refused): the hook cannot tell which
  will, so auto and plan lose the condensing altogether.
- Still to check once on `develop`: in an auto mode session, no `rtk` rewrite and no refusal.

## Files
- `plugins/repo/hooks/rtk.py`: edit.
- `tests/test_rtk_hook.py`: test.

## Done when
A command `rtk` would rewrite gets a verdict in auto mode, and is still rewritten in the modes
where that worked.
