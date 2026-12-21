# Roadmap

[Français](ROADMAP.fr.md)

Where ion-repo is going, and in what order. This page is drawn from
[the backlog](docs/backlog/backlog.md#-releases), where every open ticket has its release (the 1,070
[ion repo score ideas](docs/backlog/backlog.md#-ion-repo-score-the-thesis) included, made tickets; those of the Ion standard moved to ion-score on 13 December 2026),
and it is redrawn whenever the plan changes. Numbers are planned, not promised: a release is
fixed once its candidate is tagged. What already shipped is in the [changelog](CHANGELOG.md).

## How ion-repo ships

- A release every two days. Each one runs first as a candidate on ion-repo's own repos: 24 hours when
  it brings something new, 2 hours when it only fixes, and none at all for a security fix.
- In `0.x`, every release bumps the patch, breaking changes included: they open the release note,
  and `ion repo update` converts them in your repo. The minor moves only at a milestone, in the release
  that reaches it: the work leading there ships under the minor before, so the organisation view of v0.9.0
  comes as v0.8.x. Strict semver starts at 1.0.
- One maintainer writes ion-repo with Claude Code, about 25 hours of session a week. The plan carries
  no dates for now: the public launch has none yet.

## Milestones

| Milestone | What it means for you | Expected |
|---|---|---|
| v0.5.0 | Any Django or Nuxt repo, made by ion-repo or not, scored in seconds against the Ion standard (ion-score's, which ion-repo runs), then brought up to it by script wherever a script can. The public launch, once v0.5.0 holds its bar. | not dated |
| v0.7.0 | Claude Code closes on its own the gaps a script leaves, each one proven by the score. | not dated |
| v0.9.0 | Every repo of an organisation (a university, an association network, a 50-person company) scored without cloning, its gaps ranked across the repos. | not dated |
| v1.0.0 | The stability promise for ion-repo itself: commands, options, generated tree, skill names and settings stop breaking. The Ion standard's rule format freezes in ion-score, on its own road. Strict semver from then on. | not dated |

The Ion standard's stacks and CI systems now follow ion-score's own roadmap: ion-repo's 1.0 does not wait for them.

## Release by release

Each release in the order it ships: what it brings, why its work goes together, and how much of
the backlog it takes (its tickets). Something missing, or wanted sooner?
[Open an issue](https://github.com/antoine-tena/ion-repo/issues): the plan moves with what people ask for.

<!-- roadmap:start: drawn from docs/backlog/releases/ by scripts/roadmap.py -->

### v0.4.x · 9 releases

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v0.4.11 | Never lets it rot, ion-repo first | kiln-bot runs ion-repo's workflows with write access in other people's repos: each commit it brings is proven first, and ion-repo's own workflows pass zizmor and carry provenance before anyone runs them. kiln-bot on a test repo is a box of the launch gate (ion-repo#T-03). Before that theme, this release moves everyone to Ion: the last `kiln-cli`, on antoine's request of 1 November 2026. | 3 tickets |
| v0.4.13 | What the last sessions tripped on | Real sessions of late October hit these, each small: the release, the merge, a long session, a first `ion repo check`. They cost time now, so they go before the moves. | 10 tickets |
| v0.4.14 | Ion all the way: the last kiln names, a family updated at once | The rename to Ion left names behind and made a family of repos slow to update; both are felt at every update, so they go before the moves, which ship through the same update. | 4 tickets |
| v0.4.15 | A tool's piece reaches a repo: the small moves | The way decided in ion-repo#T-394 (docs/reference.md, "Pieces of other Ion tools") built into `ion repo new` and `ion repo update`, then proven on the three smallest moves. ⚠ breaking: skill names, each with a forward and its conversion in `ion repo update`. | 4 tickets |
| v0.4.16 | The server in ion-host | The biggest move, alone in its release: production deployments depend on it. ⚠ breaking: the generated tree, the `deploy` question, `--vps`, with their conversion. | 1 ticket |
| v0.4.17 | The grid in ion-score | The last move, after ion-repo runs on ion-render (ion-render#T-07, one engine at a time). It closes the map of the moves. | 2 tickets |
| v0.4.18 | A client site's foundations: mail, dates, personal data | What annski and the booking site of emberstudio needed and the Django template lacks: mail that arrives, calendar dates that hold across daylight saving, a person's data exported and erased, the stack's versions in one checked file. | 1 ticket |
| v0.4.19 | Bookings and payments that hold | The money side of a client site: a slot booked once, a payment provider switched without a code change, a form guarded without locking people out. | 3 tickets |
| v0.4.20 | A fleet: many client sites in one repo | One repository per site does not scale to a hundred sites: the template with its per-site checks, then the pinned core versions. Asked in https://github.com/antoine-tena/ion-repo/issues/96. Done (2026-12-09): the template and its checks (ion-repo#T-469), pinned core versions and a site leaving the fleet (ion-repo#T-470). Issue #96 closed. `ion repo preview --site <slug>` added for `ion maintain propose` (ion-repo#T-471). Nothing left in this release. Relay of 2026-12-10 (orchestration session), develop `22a33f0` before this relay. | fixes as they come |

### v0.5.x · 10 releases

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v0.5.0 | Public launch: the proof and the page | Milestone decided by antoine (16 October 2026), its content defined on 17 October: the version the launch waits for (ion-repo#T-03). The proof (ion-repo's own repos at 100) and the page that shows it, the potential line as its demo. No study and no new demo: the recorded demos stay (antoine, 30 October 2026). | 9 tickets |
| v0.5.1 | Before the launch: the rehearsal, and the bugs already known | Fixes only from here to the launch. | 12 tickets |
| v0.5.2 | Before the launch: what the rehearsal found | The fixes of ion-repo#T-142, nothing else. | fixes as they come |
| v0.5.3 | Launch day | Promoted two days before the launch by the next candidate: the version strangers install. Gate checked that evening at 20:00; nothing is promoted on launch day. | 1 ticket |
| v0.5.4 | The first week with strangers | Promoted after the launch. What the launch brings in (issues, reports, the first gap reports of ion-repo#T-38) comes first; these give way to it. From here each milestone is announced (ion-repo#T-118). | 13 tickets |
| v0.5.5 | A score you can trust: the false alarms of real repos, gone | Strangers' repos hold fixtures, vendored and generated code, templates, READMEs in other languages: each class of false alarm is handled once, in the engine, and stays fixed by a test; the reference repo's score in every note says when the standard moved. | 1 ticket |
| v0.5.6 | Show your score | The image that travels by itself, and anyone's repo scored from its URL: the launch's visitors become its messengers. | 3 tickets |
| v0.5.7 | Claude pays less per session | Context length is the cost (measured on 22 October): skills that run one ion-repo command, a ladder before writing code, context files kept under a budget, the score shown without Claude asking for it. | 5 tickets |
| v0.5.8 | ion-repo never makes you wait | The same features, sooner: what was measured slow on 24 October (the suite every release waits for, the session start, `ion repo status`, each Bash call, the install), and the score's own start, benchmarked in CI. | 10 tickets |
| v0.5.9 | Updates you take without reading them | Asked at your pace, applied in one step, proven on real upgrade paths, the score before and after shown, Claude told what changed in its rules. | 6 tickets |

<details><summary><b>v0.6.x</b> · 7 releases</summary>

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v0.6.0 | `ion repo fix`: more gaps closed, faster, from scripts | The code's own rules get converters, the checks run once with a bisection on red, the options kiln-bot and the skills need; a fresh `ion repo new` repo leaves `ion repo fix` nothing to do. | 2 tickets |
| v0.6.1 | Findings where people look | With rules that test themselves (v0.5.11) to build on: in the pull request, the CI's summary and GitHub's code scanning, written without a flag; repo-local rules in the Ion standard's format. | 2 tickets |
| v0.6.2 | The Ion standard grows: the exact rules first, three new themes | ion-score#T-11 opens here, its other boxes being the theme releases below: the rules a detector decides exactly today, the first rule of `licensing`, `infrastructure` and `data-science`, and the template held to every new rule by its own test. | 2 tickets |
| v0.6.3 | Repos safe to hand to an agent | What Claude Code users need first (17 October): narrow permissions, pinned MCP servers, no secret an agent can read, model calls with limits; plugins and MCP servers scored as a kind of their own. | 7 tickets |
| v0.6.4 | The roadmap Claude reads without exploring | The input of v0.7.0: each gap a context pack with its recipe and its proof, ordered by points per token, cut into batches that fit a session. | 1 ticket |
| v0.6.5 | Tests at the lowest token cost | The other half of v0.7.0: generators that cost no tokens in the template, coverage and surviving mutants measured by script, Claude on the holes only. | 2 tickets |
| v0.6.6 | Strangers' repos run as they are | `ion repo dev` brings up any adopted repo without a question, on podman or Docker, whichever the machine has. | 4 tickets |

</details>

<details><summary><b>v0.7.x</b> · 10 releases</summary>

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v0.7.0 | Claude closes the gaps alone | Milestone decided by antoine (16 October 2026: Claude does the work in the repo), its content re-scoped to the vision: the roadmap worked unattended within a budget, each pull request kept to its places, the cost of a judgment gap measured, a fix made twice turned into a converter. | 5 tickets |
| v0.7.1 | Less code to carry | The vision's fourth pillar, measured before anything is built: the compressor's dry run, removals proven by types, tests and behaviour, the slimming rules promoted once precise. | 1 ticket |
| v0.7.2 | Claude in the team's flow | A red CI made green on the machine, the roadmap as issues and good first issues, a summary a human reads in their language, a file other agents can read too. | 4 tickets |
| v0.7.3 | The Ion standard kept current: its sources watched | Every week the sources are read, the data bundle refreshed, the rules whose sources moved flagged; each release note carries the standard's diff. | 1 ticket |
| v0.7.4 | `ion repo new` fits the person | The quick door and the tailored one share the recap and the machine profile: built together. ⚠ breaking: the size question becomes three questions and `--all-questions` gives way to the tailored mode, both converted by `ion repo update`. | 2 tickets |
| v0.7.5 | For more people | Tutorials that keep bringing visitors, the roadmap as a GitHub Project, a page per rule where searches land, the study every quarter, a folder or a zip scored as well as a repo. | 3 tickets |
| v0.7.6 | One answer to "what is this repo" | Score, fix, adopt, dev and check read one model: components with their roles, so a Django rule never reads `frontend/` and one helper script doesn't make a repo Python. | 1 ticket |
| v0.7.7 | Rules per component: versions, tools, evidence | Each fact says where it comes from and how sure it is; rules can say `django >= 4.2` or "your formatter"; a component is scored alone. | 1 ticket |
| v0.7.8 | Mature tools as detectors | ruff, shellcheck and their kin mapped onto Ion standard rules, pinned and cached, never downloaded without asking; the faster checkers measured against the ones they would replace. | 1 ticket |
| v0.7.9 | Instant the second time | One listing from git, one matcher for every rule, a cache keyed by blob SHA: a warm run recomputes nothing unchanged, in under 50 ms. | 1 ticket |

</details>

<details><summary><b>v0.8.x</b> · 11 releases</summary>

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v0.8.0 | Precision measured on a thousand repos | A labelled corpus re-scored at every candidate, precision and recall per rule as a release gate, new detectors in shadow first; the radar moves on that evidence only. | 1 ticket |
| v0.8.1 | Tests that prove something | Tests per component that assert, run shuffled and in parallel, without network or sleep, coverage that only rises; a front with no backend gets its smoke test. | 1 ticket |
| v0.8.2 | Progress, not perfection: no new finding | The score of a change, a comparison with any ref, gates on new findings only, scores kept in git notes and drawn as a curve. | 1 ticket |
| v0.8.3 | One funnel for every repo, new or old | `ion repo adopt` as score, lay, fix, roadmap, its result shown before it runs; baselines for the gradual path; the template a repo started from recognised; `ion repo new` as the same funnel run on an empty folder. | 1 ticket |
| v0.8.4 | Only what changed, right after each edit | Tests and score rechecked on the changed files only, on save and in Claude Code's edit hook, in milliseconds. | 3 tickets |
| v0.8.5 | `--deep`: the repo's own checks, in a sandbox | Opt-in, in a throwaway copy with the network off: the install from the lock, the tests (flaky, order, network, clock), Django's deploy check, type checkers at their strictest, a clean clone. | 1 ticket |
| v0.8.6 | `--deep`: the app built and probed | Images built and scanned, migrations applied and reversed, the API fuzzed, the front rendered for axe and Lighthouse, the app served and probed, a deployed URL on request. | 1 ticket |
| v0.8.7 | What the Ion standard doesn't know, shown | Every tracked file claimed by a fact or listed, fingerprints as data from Linguist and SchemaStore, the gap reports carrying them, corrections counted as signals. | 1 ticket |
| v0.8.8 | Every kind of repo | A library, an awesome list, a template, a fork or an archive each held to what it needs; the kind and what ion-repo assumed on the report's first lines, with their evidence. | 1 ticket |
| v0.8.9 | Profiles read from the repo, never asked | Solo, association, company or university, inferred from signals; criticality raises the bar by itself; moving up applies the new rules as ratchets. | 1 ticket |
| v0.8.10 | Coursework and research | A course's repos scored on what a student can act on, a teacher's guide, research artefacts that can be reproduced and cited. | 1 ticket |

</details>

<details><summary><b>v0.9.x</b> · 2 releases</summary>

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v0.9.0 | A whole organisation's repos | Milestone decided by antoine (16 October 2026: ion-repo for teams and organisations), re-scoped to the vision's targets: a university, an association network, a 50-person company; large companies come later. Every repo scored remotely without cloning, gaps ranked by how many repos share them. | 2 tickets |
| v0.9.1 | The charter and the Ion standard, one engine | Decision 4, before the format freezes: shared detectors first, then the charter as the standard's rules in strict or ratchet regime, its IDs kept as aliases; rule files checked by a published schema. ⚠ breaking: `charter.toml` lists Ion standard rule IDs with their regime, converted by `ion repo update`. | 1 ticket |

</details>

<details><summary><b>v1.0.x</b> · 1 release</summary>

| Release | What it brings | Why together | Planned work |
|---|---|---|---|
| v1.0.0 | The Ion standard others build on | Milestone decided by antoine (16 October 2026), its bar set on 25 October 2026: the public stability promise for ion-repo itself: commands, options, generated tree, skill names and settings stop breaking. The Ion standard's rule format freezes in ion-score, on its own road (ion-score#T-07 and its milestones). From here, strict semver: breaking → major, `feat` → minor. | 1 ticket |

</details>

<!-- roadmap:end -->
