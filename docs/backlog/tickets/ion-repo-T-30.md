# ion-repo#T-30 · README and English docs for strangers, with the demos already recorded
- **Type**: task
- **Priority**: 🟠 important
- **Status**: todo — since 2026-12-22 the guides, the standard's pages and the comparison are on develop; left: the README's first screen (proposed below), the default branch, a good first issue, the kiln-bot recording
- **Opened**: 2026-10-16
- **Effort**: L · **Owner**: @antoine-tena · **Due**: —
- **Origin**: ion-repo#T-03 prerequisites; issues #37 and #38; rewritten 17 October 2026 for the vision

- [x] Today's README brought to the level of the best (20 October 2026, branch
  `docs/showcase`), after measuring the READMEs of 70 repos of 10,000 stars or more (uv, ruff,
  Bun, ripgrep, fzf, mise, Claude Code…): the pixel ion-repo on top, one promise, three badges that
  measure something (beyond five, popular npm packages get fewer downloads: Trockman et al.,
  ICSE 2018), a recorded demo first, plain bullets, the words of a visitor, a comparison where
  the others win rows too; the help screen, the rule list and the update note moved to the
  reference. `tests/test_docs.py` now fails on the marks readers take for AI writing (em dashes,
  list items opened in bold or by an emoji, sales words), on a README whose images or links
  would break on PyPI, and on a demo that types what ion-repo no longer offers.
- [x] Demo recorded with vhs (`docs/assets/kiln-new.tape`, `scripts/demo_shell.sh`): `ion repo new`,
  its three questions, then `ion repo check` on the new repo; replayed before each candidate.
- [ ] v0.5.0 first screen: the promise (ion-repo#T-33), `uvx kiln-cli score`, then the demos already
  recorded (antoine, 30 October 2026: no study, no new demo); then how it works in five
  steps (score, fix, roadmap for Claude, verified by the script, continuous), the grid, and
  "Built for Claude Code; the score and the fixes need no AI at all".
- [x] A second tape (24 October 2026, `docs/assets/kiln-rescue.tape`): on the public
  `antoine-tena/kiln-demo-legacy`, a Django app kept deliberately outdated (never a team's
  project shown at fault), `ion repo score` 23, `ion repo adopt` 39, `ion repo fix` 65, the roadmap, a real
  Claude Code on `/repo:modernize` as a time-lapse (about ten minutes), `ion repo score` 100. The
  `ion repo new` tape now ends on `ion repo score` at 100/100.
- [ ] The kiln-bot pull request in the rescue tape, once kiln-bot exists (ion-repo#T-59).
- [x] Docs in English in `docs/` (22 December 2026): getting started, score, fix, modernize, the grid (one page per
  theme generated from the rule files: the Technology Radar that applies itself), update,
  charter, plugins, workflows, versions, in English only (ion-repo#T-177). Index `docs/README.md`; the
  versions' page is `docs/releases.md`, `docs/versions.md` being the file the charter reads for a
  stack's versions. The standard's pages come from `scripts/standard_pages.py`, and
  `tests/test_docs.py` fails when they lag, or when a guide links or types what does not exist.
- [ ] Issues #37 and #38: both already closed on GitHub (seen on 22 December 2026); left, the good
  first issue to open instead.
- [x] A comparison page, facts only (`docs/comparison.md`, each claim read and linked on
  22 December 2026): what Dependabot and Renovate, Copier and cruft,
  sp-repo-review, OpenRewrite, AWS Transform and Claude Code's `/doctor` do, and what ion-repo adds
  (from the vision's market table); the r/Python Showcase format asks for it (ion-repo#T-03).
- [ ] `ion repo new` second: "Starting a repo? It starts at 100."
- [ ] From the decisions of 26 October 2026: `ion repo score` first, then `ion repo adopt`, then `ion repo new`
  (decision 4); "the Ion standard" (ion-repo#T-346); no Ubuntu image; one line each for `ion repo check`,
  `ion repo ci` and `ion repo score` (decision 40); the review gap as the sourced why (decision 8); the
  score in Lighthouse's bands (decision 6); `uvx` first.
- [ ] The default branch becomes `main` with v0.5.0, so the repo page and `claude plugin
  marketplace add` show what the git install brings; pull requests still go to `develop`
  (CONTRIBUTING).

## The README's first screen, proposed

Written on 22 December 2026, to put in `README.md` once no other branch edits it. It replaces what
goes from the promise to the end of "Highlights"; the logo, the badges and the links stay. The two
sentences of the promise are ion-repo#T-33's to settle: the first is its draft.

```markdown
**Make any repo production-grade: score it, raise it, keep it there.**

    uvx --from git+https://github.com/antoine-tena/ion-repo ion-repo score

A score out of 100 in seconds, on the repo you have. No account, no token, nothing written.

(kiln-rescue.gif, then its caption)

Code now comes faster than anyone can review it. In
[a study of 802 developers in one company](https://arxiv.org/abs/2607.01904), merged pull requests
per developer doubled with AI, and so did the load on each reviewer. What a script can check should
not wait for a reviewer.

## How it works

1. Score: `ion repo score` measures the repo against [the Ion standard](docs/standard/README.md),
   43 sourced rules, and says where each gap is.
2. Fix: `ion repo fix` closes what a script can, one commit per rule, on a branch.
3. Roadmap: `ion repo score --roadmap` lists what needs judgment, and Claude Code works through it.
4. Proof: each gap is closed when the script that found it says so, never on the agent's word.
5. Keep: `ion repo adopt` brings the CI, the hooks and the rules, `ion repo update` keeps them
   current.

Built for Claude Code; the score and the fixes need no AI at all.

- `ion repo check`: is what I just changed clean?
- `ion repo ci`: would the CI pass on this commit?
- `ion repo score`: does the repo follow today's best practices?

## Starting a repo? It starts at 100.

(kiln-new.gif, `ion repo new my-app`)

[Getting started](docs/getting-started.md) · [Docs](docs/README.md) ·
[Compared with other tools](docs/comparison.md)
```

What to settle before it goes in, each checked on 22 December 2026:
- [ ] "It starts at 100": true of the default `app` made by v0.4.15 (100/100). With develop's
  template a `cli` scored 96 (PINNED-ACTIONS, closed by `ion repo update`), and `ion repo new my-app`
  stopped at its first commit: ruff refuses the generated backend (E501 in `config/errors.py`,
  ANN401 in `tests/test_captcha.py`). To fix before the next candidate, then replay.
- [ ] The score's bands (decision 6): ion-score's badge still changes color at 50, 70 and 90, and
  its label still reads `kiln_score`; its report still says `ion repo grid` (ion-repo#T-346).
- [ ] `antoine-tena/kiln-demo-legacy`, which the README tells readers to clone, is private: 404 for
  a stranger. Public again, or the link removed (antoine).
- [ ] The rescue tape's figures (23, 39, 65, 100) are those of October; the same steps now give 23,
  44, 70 before Claude Code.
- [ ] Without a tag, the git install takes the default branch: `score` and `fix` run, `new`, `adopt`
  and `update` refuse ("not a release"). Settled by the default branch becoming `main` (box above).
