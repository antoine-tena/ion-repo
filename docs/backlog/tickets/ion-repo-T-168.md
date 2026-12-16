# ion-repo#T-168 · A repo from `ion repo new` + `gh repo create --push` has no CI workflow on GitHub
- **Type**: bug
- **Priority**: 🟠 important
- **Status**: in progress — branch fix/t168-new-repo-ci-workflow, since 2026-12-16; blocked on a probe on GitHub
- **Opened**: 2026-10-21
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: ion-repo#T-05 probe, 2026-10-21

After the first push, `ci.yml` was not registered (dispatch answered 404 for minutes); a second
commit touching the file registered it. Reproduce with `ion-repo publish`, then find out whether it
is GitHub's or ion-repo's doing.

2026-12-16, checked locally (ion-repo 4e4278e, `new --type cli --size small --no-github`, then the
push of `publish` to a bare repo): `.github/workflows/ci.yml` is in the single commit that both
`main` and `develop` hold and both arrive with it, so ion-repo does not leave the file out. By
default (`ci_runner=local`) its only triggers are `workflow_dispatch` and `workflow_call`: the
first push starts no run. Whether GitHub then fails to register it, and whether the order of
`publish` (empty repo, both branches pushed at once, default branch set to `develop` afterwards)
causes it, can only be seen on a real GitHub repo. No fix written without that reproduction.
