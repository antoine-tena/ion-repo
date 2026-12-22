# ion-repo#T-154 · Show your score: a badge other repos display
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: todo — badge (label `ion score`, decided) and report in ion-score's develop since 2026-12-22; waits for its next release ([the list](../releases/README.md#waits-for-ion-scores-next-release)), then who publishes the live badge's JSON, the README section
- **Opened**: 2026-10-20
- **Effort**: S · **Owner**: @antoine-tena · **Due**: —
- **Origin**: README study, 20 October 2026; after ion-repo#T-46

The image that travels by itself: GitHub's code search finds the Ruff badge in about 7,800
READMEs, OpenSSF Scorecard's in about 25,000, github-readme-stats cards in about 247,000. A score
is a badge that measures something, the kind a study of 294,941 npm packages found reliable and
lasting (Trockman et al., ICSE 2018), whose authors ask for badges of "conformance to coding
standards".
- [ ] `ion repo score --badge`: the Markdown of a shields.io endpoint badge, its JSON kept up to date
  by kiln-bot (ion-repo#T-59) or the CI.
  Written in ion-score: `--badge` (frozen, label `ion score`, Lighthouse's bands), `--badge
  --json` (the endpoint's JSON), `--badge --endpoint URL` (the live badge's Markdown). Badges
  named `kiln_score` are shields.io addresses holding their own number: they stay up. Left: who
  publishes the JSON, and where (L07); ion-score's release.
- [ ] A "Show your score" section in the README, as Ruff has; ion-repo's own badge on top (ion-repo#T-90).
- [x] The `ion repo score` output made to be screenshotted: the score large, the ion-repo, 80 columns.
  The logo (the banner, here) shows with the pinned ion-score; the large digits and the wrapping
  come with its release. A path or an address longer than the line stays whole.

From the ion-repo score ideas of 24 October 2026:
- [ ] **L07** A live badge: kiln-bot publishes a shields.io endpoint JSON (Pages or a gist) instead
  of a number frozen in the README (ion-repo#T-154).

## Text of the "Show your score" section

To put in the README once ion-score is released (`--endpoint` once the JSON has an address):

````markdown
## Show your score

```console
$ ion repo score --badge
```

prints the Markdown of your repo's badge, red under 50, orange to 89, green from 90:

[![ion repo score](https://img.shields.io/badge/ion_score-92%2F100-brightgreen)](https://github.com/antoine-tena/ion-repo)

The number is the one of the day you ran it. For a badge that stays current, have your CI publish
the output of `ion repo score --badge --json` at a public address, then:

```console
$ ion repo score --badge --endpoint https://example.org/ion-score.json
```
````
