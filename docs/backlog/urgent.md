# Urgent

What only a human on the team can do: access to grant, a payment, a decision, an action in a web
console. One checkbox per action, as `- [ ] action — for whom`, removed once done. Claude Code's
status line counts the open boxes ("urgent N").

- [ ] A mail account for the daily digest, its `MAIL_HOST`, `MAIL_PORT`, `MAIL_USER`, `MAIL_PASSWORD`, `MAIL_FROM` and `MAIL_TO` set at https://github.com/antoine-tena/ion-repo/settings/secrets/actions (ion-repo#T-349) — for antoine
- [ ] A GitHub Project titled exactly `ion-repo roadmap`, made public, created at https://github.com/antoine-tena?tab=projects (ion-repo#T-58) — for antoine
- [ ] A classic token with the `project` scope alone (a user's project refuses fine-grained ones), created at https://github.com/settings/tokens/new?scopes=project&description=ion-repo-roadmap (ion-repo#T-58) — for antoine
- [ ] That token set as the `PROJECT_TOKEN` secret at https://github.com/antoine-tena/ion-repo/settings/secrets/actions/new, then the Project workflow run once at https://github.com/antoine-tena/ion-repo/actions/workflows/project.yml (ion-repo#T-58) — for antoine
- [ ] A Discussions category `The grid` (slug `the-grid`, open-ended discussion) added at https://github.com/antoine-tena/ion-repo/discussions/categories/new ; Ideas, Q&A and Show and tell exist already (ion-repo#T-58) — for antoine
- [ ] The branch `feat/t350-launch-metrics` of `ion-repo-measures` merged into `main` and pushed (the weekly run only starts from `main`), compared at https://github.com/antoine-tena/ion-repo-measures/compare/main...feat/t350-launch-metrics once pushed (ion-repo#T-350) — for antoine
- [ ] A fine-grained token on `ion-repo` alone, Administration and Issues read-only, created at https://github.com/settings/personal-access-tokens/new?name=ion-repo-traffic&administration=read&issues=read (ion-repo#T-350) — for antoine
- [ ] That token set as the `TRAFFIC_TOKEN` secret at https://github.com/antoine-tena/ion-repo-measures/settings/secrets/actions/new, then the workflow run once at https://github.com/antoine-tena/ion-repo-measures/actions/workflows/metrics.yml (ion-repo#T-350) — for antoine
