# Feuille de route

[English](ROADMAP.md)

Où va ion-repo, et dans quel ordre. Cette page est tirée [du backlog](docs/backlog/backlog.md#-releases),
où chaque ticket ouvert a sa version (les 1 070
[idées de ion repo score](docs/backlog/backlog.md#-ion-repo-score-the-thesis) comprises, devenues des
tickets ; celles du standard Ion sont passées à ion-score le 13 décembre 2026), et elle
est redessinée à chaque changement du plan. Les numéros sont prévus, pas promis : une version est
arrêtée dès que sa candidate est taguée. Ce qui est déjà sorti est dans le [journal](CHANGELOG.md).

## Comment ion-repo sort ses versions

- Une version tous les deux jours. Chacune tourne d'abord en candidate sur les repos d'ion-repo :
  24 heures quand elle apporte du neuf, 2 heures quand elle ne fait que corriger, aucune attente
  pour une faille de sécurité.
- En `0.x`, chaque version monte le correctif, changements cassants compris : ils ouvrent la note
  de version, et `ion repo update` les convertit dans votre repo. La mineure ne monte qu'à une étape,
  dans la version qui l'atteint : le travail qui y mène sort sous la mineure d'avant, si bien que
  la vue d'une organisation de la v0.9.0 arrive en v0.8.x. Le semver strict commence à la 1.0.
- Un seul mainteneur écrit ion-repo avec Claude Code, environ 25 heures de session par semaine. Le plan
  ne porte pas de dates pour l'instant : le lancement public n'en a pas encore.

## Étapes

| Étape | Ce que ça change pour vous | Prévue |
|---|---|---|
| v0.5.0 | N'importe quel repo Django ou Nuxt, créé par ion-repo ou non, noté en quelques secondes face au standard Ion (celui d'ion-score, qu'ion-repo lance), puis mis à niveau par script partout où un script le peut. Le lancement public, une fois que la v0.5.0 tient sa barre. | pas de date |
| v0.7.0 | Claude Code comble seul les écarts qu'un script laisse, chacun prouvé par la note. | pas de date |
| v0.9.0 | Tous les repos d'une organisation (une université, un réseau d'associations, une entreprise de 50 personnes) notés sans les cloner, leurs écarts classés d'un repo à l'autre. | pas de date |
| v1.0.0 | La promesse de stabilité d'ion-repo lui-même : commandes, options, arborescence générée, noms des skills et réglages cessent de casser. Le format des règles du standard Ion se fige dans ion-score, sur sa propre route. Semver strict à partir de là. | pas de date |

Les stacks et les CI du standard Ion suivent désormais la feuille de route d'ion-score : la 1.0 d'ion-repo
ne les attend pas.

## Version par version

Chaque version dans l'ordre où elle sort : ce qu'elle apporte, pourquoi son travail va ensemble,
et ce qu'elle prend du backlog (ses tickets). Le détail est repris tel quel du backlog, tenu en
anglais. Il manque quelque chose, ou vous le voulez plus tôt ?
[Ouvrez une issue](https://github.com/antoine-tena/ion-repo/issues) : le plan bouge avec ce qu'on lui demande.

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
| v0.6.3 | Repos safe to hand to an agent | What Claude Code users need first (17 October): narrow permissions, pinned MCP servers, no secret an agent can read, model calls with limits; plugins and MCP servers scored as a kind of their own. | 5 tickets |
| v0.6.4 | The roadmap Claude reads without exploring | The input of v0.7.0: each gap a context pack with its recipe and its proof, ordered by points per token, cut into batches that fit a session. | 1 ticket |
| v0.6.5 | Tests at the lowest token cost | The other half of v0.7.0: generators that cost no tokens in the template, coverage and surviving mutants measured by script, Claude on the holes only. | 2 tickets |
| v0.6.6 | Strangers' repos run as they are | `ion repo dev` brings up any adopted repo without a question, on podman or Docker, whichever the machine has. | 3 tickets |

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
