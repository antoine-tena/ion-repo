# Versions and releases

[Docs](README.md) · before: [Workflows](workflows.md) · next: [ion-repo compared](comparison.md)

ion-repo is in `0.x`: each release raises the last number, breaking changes included, and the
middle one marks a milestone. Strict semver starts at 1.0.

- Breaking changes come first in the [changelog](../CHANGELOG.md), and `ion repo update` converts
  your repo.
- What is only yours to do becomes a ticket in your repo's backlog.
- A release is first a candidate, used on real repos for a day (two hours when it only fixes),
  then promoted if its CI is green and its update was rehearsed on copies of those repos.
- Your repo stays at the release it follows until you run `ion repo update`: its CI quotes
  ion-repo's workflows at that release.

`ion-repo --version` gives the tool's version, and `.copier-answers.yml` the one your repo follows.
`ion repo doctor` compares both with the latest release.

What comes next: the [roadmap](../ROADMAP.md). How a candidate is cut and promoted:
[releases](reference.md#releases).
