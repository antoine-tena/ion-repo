# ion-repo#T-351 · `ion repo dev` runs any repo without being told
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-26
- **Effort**: L · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q111: "incredible, but its detection must widen
  so it launches everything without being told"), decision 40

The repos of `ion repo adopt` (decision 4) are laid out every way: monorepos, Procfiles, compose
files, `package.json` scripts, Makefiles, Justfiles, devcontainers.
- [x] Detection from existing work first (doctrine 14): the files Railpack's and Nixpacks' providers
  read, rewritten in `dev/providers.py` for local servers; Procfiles, Justfiles, Makefiles,
  devcontainers, monorepo folders, compose-only repos (feat/t351-dev-auto-detect, 2026-12-22).
- [ ] Measured on a corpus of public repos: the share of repos whose servers come up with no question;
  each miss a test. Only synthetic repos so far (`tests/test_dev_providers.py`): clone some thirty
  public repos in `~/.cache`, compare `dev_processes` to what each README says to run.
