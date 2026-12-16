# ion-repo#T-485 · Post-release · remove the Homebrew formula and its secret
- **Type**: task
- **Priority**: 🟡 normal
- **Status**: todo — only after ion-repo#T-482 is merged and released
- **Opened**: 2026-12-16
- **Effort**: XS · **Owner**: —  · **Due**: —
- **Session**: claude sonnet low
- **Touches**: outside this repository; migration no; API contract no; front —
- **Origin**: ion-repo#T-482 (ion-repo off PyPI and Homebrew, stays public)

ion-repo no longer feeds the Homebrew tap. Outside this repository:

- [ ] In `antoine-tena/homebrew-ion`: remove `Formula/ion-repo.rb` and `formula_renames.json` (a last commit saying the tool moved to `uv tool install git+https://github.com/antoine-tena/ion-repo@<tag>`), or archive the repository if it holds nothing else.
- [ ] Delete the secret `HOMEBREW_TAP_KEY` of `antoine-tena/ion-repo` and the deploy key of `homebrew-ion` it matched.
- [ ] Remove the `brew` mentions left in `antoine-tena/ion`'s docs, if any.
