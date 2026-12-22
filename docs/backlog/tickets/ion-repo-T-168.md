# ion-repo#T-168 · A repo from `ion repo new` + `gh repo create --push` has no CI workflow on GitHub
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: to verify — merged on 2026-12-22; left: the next repo made by `ion repo new` or `publish` on GitHub
- **Opened**: 2026-10-21
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: ion-repo#T-05 probe, 2026-10-21

After the first push, `ci.yml` was not registered (dispatch answered 404 for minutes); a second
commit touching the file registered it. Reproduce with `ion-repo publish`, then find out whether it
is GitHub's or ion-repo's doing.

2026-12-22, done without reproduction (creating a GitHub repo was not allowed): the first push of
`publish` carries `main` alone, then `develop` (the two at once left one push event for two new
branches and no say on the default branch: the suspected cause, not proven), and it asks GitHub
whether it lists `ci.yml`, saying how to register it when it does not. Found locally on
2026-12-16: the file is in the pushed commit, and with `ci_runner=local` its only triggers are
`workflow_dispatch` and `workflow_call`, so no push starts a run.

- [x] `publish` pushes `main` alone, then `develop` (`tests/test_publish_new_repo.py`, fake `gh`).
- [x] A workflow GitHub does not list is said, with the way out.
- [ ] On a real new repo, `gh workflow run ci.yml` answers without a second commit; otherwise the
      message above shows, and the cause is GitHub's.
