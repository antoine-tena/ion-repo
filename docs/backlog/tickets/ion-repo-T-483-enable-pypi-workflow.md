# ion-repo#T-483 · Post-release · enable the `pypi` workflow again
- **Type**: task
- **Priority**: 🟡 normal
- **Status**: todo — only after ion-repo#T-482 is merged and released
- **Opened**: 2026-12-16
- **Effort**: XS · **Owner**: —  · **Due**: —
- **Session**: claude sonnet low
- **Touches**: outside this repository; migration no; API contract no; front —
- **Origin**: ion-repo#T-482 (ion-repo off PyPI and Homebrew, stays public)

The workflow was disabled on GitHub on 2026-12-16 (`gh workflow disable pypi.yml`). Its new version only builds and makes the GitHub Release, nothing publishes.

- [ ] Once the release containing ion-repo#T-482 is tagged: `gh workflow enable pypi.yml -R antoine-tena/ion-repo`.
- [ ] At the next promoted tag, check that the run makes the GitHub Release with the packages and the attestation, and that nothing reaches PyPI or the tap.
- [ ] Delete the GitHub environment `pypi` and the secret `KERAMOS_PYPI_TOKEN` of the repository (nothing uses them any more); the `.pypi/` token of ion's `config` is retired with `secrets retire` if no other tool needs it.
