# ion-repo#T-474 · The `rtk` rewrite leaves auto mode without a verdict
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: todo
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
- [ ] The hook no longer rewrites where the rewrite costs the verdict (for instance on the
  `permission_mode` it receives); elsewhere it keeps condensing.
- [ ] A test per mode.

## Files
- `plugins/repo/hooks/rtk.py`: edit.
- `tests/test_rtk_hook.py`: test.

## Done when
A command `rtk` would rewrite gets a verdict in auto mode, and is still rewritten in the modes
where that worked.
