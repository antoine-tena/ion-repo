# ion-repo#T-486 · Post-release · redraw the `kiln-flow` images without PyPI
- **Type**: task
- **Priority**: 🟡 normal
- **Status**: todo — only after ion-repo#T-482 is merged and released
- **Opened**: 2026-12-16
- **Effort**: XS · **Owner**: —  · **Due**: —
- **Session**: claude sonnet low
- **Touches**: outside this repository; migration no; API contract no; front —
- **Origin**: ion-repo#T-482 (ion-repo off PyPI and Homebrew, stays public)

`docs/assets/kiln-flow-light.svg` and `kiln-flow-dark.svg` (README, both languages) still show "the release on PyPI" in their text and alt text (`README.md` line 143, `README.fr.md` line 151). They are drawn by hand, not by `scripts/screenshots.py`.

- [ ] Redraw both SVGs (release on GitHub: a candidate tried on ion-repo's own repos, the release on GitHub, a rehearsal on a clone of the repo, then `ion repo update`), and the `alt` text of the two READMEs.
- [ ] `uv run pytest -q tests/test_docs.py` stays green.
