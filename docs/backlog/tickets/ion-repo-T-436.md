# ion-repo#T-436 · The Ion logo and its colours for the whole family
- **Type**: idea
- **Priority**: ⚪ background
- **Status**: todo
- **Opened**: 2026-11-04
- **Effort**: M · **Owner**: — · **Due**: —
- **Release**: v0.5.4
- **Origin**: antoine, 4 November 2026, after the Ion logo in flight replaced the stone kiln

The banner shows a blue-violet ion with cyan text; `ion_score.ui` still speaks stone and fire (STONE,
FIRE, EMBER, GLOW). Done in ion-repo alone, 22 December 2026; what is left is in other repos.
- [x] The status line's default palette: `ion` (violet pill, cyan to watch, orange and red kept for
  what is to handle and urgent). `stone-fire` stays a choice; a machine that already chose keeps its own.
- [x] `ion repo doctor`, `status`, `version`, the home screen and the menus: titles and choices in
  the logo's violet (`src/ion_repo/palette.py`: `TITLE`, `CHOICE`, `ACCENT`), which reads on a light and
  a dark terminal (contrast about 4 on both, the cyan 1.5 on white); orange only means "to handle".
  README's diagram in the same colours.
- [ ] In ion-score's `ui` (its repo): add the logo's `CYAN` `121;223;255` (256: 117) and `VIOLET` `103;107;246`
  (256: 63), then use violet instead of `FIRE` where it is no warning: `step()`'s ◆, `Spinner`'s wheel,
  `panel()`'s title and bullets, the titles of `score.py`, `roadmap.py`, `show.py`, `fix.py`, `gap_report.py`.
- [ ] In ion-score's `ui` too: `LOGO_PIXELS`, `LOGO` and `render_logo()` of `src/ion_repo/banner.py`, beside the
  palette, so each tool draws the logo from one place.
- [ ] Here, once that ion-score is published: raise its version, drop `palette.py`'s colours and the
  banner's copy of the logo (the banner keeps only its text; `session_start.py` keeps its copy, it runs
  without ion-repo), redraw the images (`ion-repo-grid`, `-rule` and `-update.svg` still show orange titles).
- [ ] Each tool's banner (`ion`, `ion-host`, `ion-deal`, `ion-words`…) calls it: one ticket per tool in
  its own backlog, opened once the piece ships in ion-score.
