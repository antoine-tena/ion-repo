# ion-repo#T-490 · `ion repo dev` crashes on a `Procfile.dev` service with its own name and port
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: to verify — branch fix/t490-procfile-dev-port, ready to merge
- **Opened**: 2026-12-22
- **Effort**: XS · **Owner**: — · **Due**: —
- **Session**: claude sonnet low · agy gemini-4-hydrogen low
- **Touches**: src/ion_repo/dev; migration no; API contract no
- **Origin**: audit of the engines (ion-repo#T-359), 2026-12-22, ticket 1 of its section 6

A `Procfile.dev` line `web1: python3 server.py --port 18101` ended in `KeyError: 'web1'`:
`Ports.moves()` looked up the stack port of every service whose port was not one.

- [x] A failing test first.
- [x] Such a service starts on its port.
- [x] A taken port is refused with its holder named.

## Files
- `src/ion_repo/dev/ports.py` — edit
- `tests/test_dev_procfile_port.py` — test
