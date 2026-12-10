# ion-repo#T-478 · `ion repo open`: a page, a file or a folder on the person's desktop, WSL included
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-10
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: `src/ion_repo/` (new `open` command), `tests/`, both references; migration no; API
  contract no
- **Release**: v0.5.7
- **Origin**: `/learn:distill` of 2026-12-10, many sessions ("open me the PDF", "open the folder",
  "open the page in Firefox")

On WSL each session finds again how to reach Windows: it guesses the path of `firefox.exe`, or
calls `cmd.exe`, which a session isolated in a worktree refuses.

- [ ] `ion repo open <url|path>`: on WSL, the Windows default browser or the explorer (the path
  translated with `wslpath -w`); `open` on macOS, `xdg-open` elsewhere.
- [ ] `--with firefox` opens in a named browser, found where Windows says it is installed.
- [ ] A missing file is said so, and nothing opens.
- [ ] The generated rules name the command where they speak of showing something to the person.

## Files
- `src/ion_repo/cli.py`: edit, the command.
- `src/ion_repo/`: edit, a new module for it.
- `tests/`: test, the command built for each system, the missing file.
- `docs/reference.md`, `docs/reference.fr.md`: edit.

## Done when
From a worktree session on WSL, a PDF and a local page open in one call each.
