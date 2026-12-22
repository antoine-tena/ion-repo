# ion-repo's own engines against the maintained tools (ion-repo#T-359)

Measured on 2026-12-22 on ion-repo `6b11ba9a` and ion-score 0.1.2. Question asked of each engine:
keep, wrap or replace (doctrine 14 of `vision.md`: ion-repo's code is the glue, the standard, and
what nobody else does).

| Engine | Set against | Verdict | Deciding fact |
|---|---|---|---|
| `ion repo dev`, process runner | pitchfork, dekit (ex-mprocs), process-compose | **Wrap, after a pilot** (pitchfork) | The only one that refuses a port held by a stranger, as ours does, and is no slower |
| `ion repo ci`, replay | act | **Keep** | 5 to 10 times faster than act in a container, and plays ion-repo's workflows without a token |
| Charter, syntax rules | ast-grep, Opengrep, Semgrep | **Wrap** (ast-grep) | Same places found, 5 times faster or more, fewer false positives |
| Charter, the rest | none does it | **Keep** | Ratchets, floors, justified exceptions, rules over a whole repo |
| Grid detectors | ruff, oxlint, zizmor, hadolint | **Replace rule by rule** | `NO-ANY` misses 44 % of cases, `NOQA-CODES` 95 %; other rules are equal or better |
| `ion repo fix`, converters | pinact, zizmor, OpenRewrite | **Keep**, except the injection one (zizmor) | Ours pins without GitHub's quota; OpenRewrite's recipes have a closed licence |

## Conditions

- WSL2, 16 cores, 15 GB. **The machine was loaded by other agents**: load average 12 to 53 in most
  runs, so compare tools within a table, not across tables. Runs of the tools compared alternate or
  follow each other; medians, with min and max.
- Rules, detectors: every tool under `nice`, pinned to the same 4 cores, 4 threads at most
  (`--jobs 4`, `--threads 4`, `RAYON_NUM_THREADS=4`); ours are single-threaded. The process runners
  and act had `nice` or nothing, and no thread limit.
- Public corpora: django `75c35645` (7,109 files), nuxt `0f7e344b` (3,313), saleor `30e96205`
  (4,749); one private production repo, aggregates only.
- *Read* marks what comes from a tool's documentation, not from a run.

## 1. `ion repo dev`: wrap pitchfork, after a pilot

Same `Procfile.dev`: three small HTTP servers and one worker without a port. Seven runs each,
alternated, in milliseconds. Every runner served 3 of 3 and left no process behind.

| Tool | Up, median (min–max) | Down, median (min–max) |
|---|---|---|
| ion | 4,726 (4,420–7,397) | 1,482 (1,094–3,153) |
| dekit 0.12.0 | 1,205 (1,115–2,695) | 269 (196–1,061) |
| process-compose 1.130.0 | 2,080 (1,595–4,342) | 306 (137–667) |
| pitchfork 2.40.0 | 3,395 (3,192–4,120) | 231 (114–678) |

Load 37 to 53. About 3 s of ion's and pitchfork's time is the delay both give a process without a
port. With the three servers alone, in another series of 7: ion 2,462 (2,022–4,042), pitchfork
1,328 (1,189–13,579). Two earlier series gave the same order.

**Precision: a stranger holds the second server's port.**

- ion refuses and names the holder, exit 1.
- pitchfork checks before starting: it names process and PID and fails or, with `bump`, takes the
  next free port and gives it in `$PORT`.
- dekit says the service is ready, exit 0; five seconds later it shows it exited.
- process-compose says "Ready", exit 0, and keeps `HEALTH Ready` once the process is dead; in one
  rerun `project is-ready --wait` never returned.

In a second git worktree, pitchfork gave each server a free port and stopped only its own.

**Upkeep and licence.** pitchfork: MIT, v2.40.0 of 2026-12-21, 748 stars, one main author (the
author of mise). dekit: MIT, v0.12.0 of 2026-12-15, one author. process-compose: Apache-2.0,
v1.130.0 of 2026-12-19, mostly one author. overmind, hivemind and honcho have had no release since
2024 or before. Ours: `background.py` and `foreground.py`, 538 of dev's 2,059 lines.

**What stays ours**: stack detection, containers, `.env`, and rewriting ports and URLs from one
server to another. No runner does it.

**Why a pilot first.** Not tested: a real Django and Nuxt project under pitchfork, macOS, the
foreground mode. pitchfork is young, is a separate binary to install (25 MB), and leaves a
supervisor running (about 20 MB of memory). The time gained alone would not justify the change.

**Defect found in ours**, still on develop `d5e191b9`: a `Procfile.dev` service with its own name
and its own port crashes `ion repo dev` with `KeyError: 'web1'` (`Ports.moves()`,
`src/ion_repo/dev/ports.py`). The timings above work around it by registering the three names.

## 2. `ion repo ci`: keep

Same job (checkout, setup-uv, `uv sync`, ruff, mypy, pytest), three runs in order, in seconds:

| Tool | Run 1 | Run 2 | Run 3 |
|---|---|---|---|
| ion `--cold` | 25.6 | 10.5 | 9.5 |
| ion, unchanged commit | 0.44 | 0.45 | 1.6 |
| act 0.2.99, container (podman) | 444.9 | 139.7 | 110.4 |
| act, on the host | 105.5 | 27.9 | 20.8 |

- act needs an image (1.7 GB, 3 min 29 s to pull, not counted above).
- On a generated repo that calls ion-repo's four reusable workflows, ion plays all four jobs (30.3 s,
  then 21.5 s). act without a GitHub token failed `backend` and `charter` (`Input required and not
  supplied: token`), passed `secrets-scan`, and was cut at 540 s during `security`. Not tried with
  a token.
- act really runs the `uses:` steps, which ion only lists as not replayed. It ignores
  `permissions`, `concurrency`, `timeout-minutes` and `continue-on-error`
  (*read*, <https://nektosact.com/not_supported.html>).
- act: MIT, v0.2.99 of 2026-11-28, very widely used. *Read* only: wrkflw (MIT, v0.9.0 of
  2026-11-26), gitlab-ci-local (MIT, GitLab only), dagger 1.0.0 (Apache-2.0, pipelines rewritten in
  its own model), redwoodjs/local-ci (no recognised licence).

What no other tool gives: a verdict in a git note, reused as long as the watched files are the same.

## 3. The charter: ast-grep for the syntax rules, ours for the rest

Five rules written for each tool: `logging`, `signals`, `constant-time`, `personal-data`,
`django-locks`.

**Precision**, findings compared one by one, outside tests:

| Rule | Corpus | Charter | ast-grep | Difference |
|---|---|---|---|---|
| `constant-time` | saleor, django | 3, 23 | 3, 23 | none |
| `django-locks` | saleor, django | 89, 1 | 89, 1 | none |
| `logging`, files | saleor | 85 | 84 | hidden folder skipped; needs `--no-ignore hidden` |
| `logging`, files | django | 48 | 45 | 3 **false positives of the charter**, in docstrings |
| `signals` | django | 11 | 10 | 1 false positive of the charter, in a docstring |
| `personal-data` | all | 0 | 0 | proves nothing; see below |

- `personal-data`, on a fixture of 5 offending calls: ast-grep reports all 5 (after one correction of
  my rule), the charter 3. It accepts the other 2 because of one `# Personal data:` comment: the
  call right below it, and the next one too, since an exception covers 8 lines.
- On the private repo ast-grep also reports 41 locks and 6 comparisons the charter accepts thanks to
  a written reason. That exception, the ratchets and the waivers have no equivalent: they stay ours.
- Semgrep and Opengrep add 7 (saleor) and 27 (django) comparisons with a constant, because my
  rule did not exclude them: a limit of the rule, not of the tools.

**Speed**, saleor, five rules, 4 threads, 4 cores, in seconds:

| Tool | Wall, median (min–max) | CPU | Runs | Load |
|---|---|---|---|---|
| Charter | 19.6 (11.4–22.8) | 18.7 | 5 | 12 to 24 |
| ast-grep 0.51.4 | 3.6 (3.2–4.4) | 10.4 | 5 | 12 to 24 |
| Charter, earlier series | 41.3 (30.6–48.3) | 27.7 | 5 | 30 to 40 |
| ast-grep, earlier series | 2.9 (2.5–3.5) | 10.5 | 5 | 30 to 40 |
| Opengrep 2.2.0, earlier series | 39.3 | 93.7 | 3 | 30 to 40 |
| Semgrep 1.190.0, earlier series | 64.3 | 134.5 | 3 | 30 to 40 |

- One edited file (the hook's case): charter 0.29 s, ast-grep 0.02 s, 15 runs.
- The private repo's whole charter: 8.4 s (7.2–9.1), 5 runs. Each rule parses each file again
  (6,360 parses for about 2,059 files), yet a rough shared cache gained nothing measurable on
  saleor (18.9 s against 19.4 s).

**Licence and upkeep.** ast-grep: MIT, 0.51.4 of 2026-12-12. Opengrep: LGPL-2.1, 2.2.0 of
2026-12-16. Semgrep: engine LGPL-2.1, its own rules for internal use only
(*read*, <https://docs.semgrep.dev/licensing>). Neither is taken: in
this series Opengrep was no faster than the charter and Semgrep slower, both for 3 to 5 times its
CPU time, and they weigh 155 to 347 MB installed.

**Stays ours**: ratchets, coverage floors, waivers, written reasons, and rules over a whole repo
(migrations, versions, copies, plugin). squawk, mypy and coverage are already wrapped.

## 4. The grid's detectors (ion-score): replace rule by rule

| Rule | ion | Existing tool | Verdict |
|---|---|---|---|
| `NAIVE-DATETIMES` | 140 (django) | ruff `DTZ003/4/5`: the same 140 | Replace |
| `NOQA-CODES` | 8 (django) | ruff `PGH004`: 153. Ours misses `# NOQA` in capitals (145) | Replace |
| `NO-ANY` | 961 lines (nuxt) | oxlint `no-explicit-any`: 1,675, 940 shared. Ours misses 735 (`any[]`, `Record<string, any>`) and has 21 false positives in strings and comments | Replace |
| `BARE-EXCEPT`, `TYPE-IGNORE-CODES` | 0 | ruff: 0 | Not proven; needs fixtures |
| `SQL-PARAMETERS` | 74 (django) | ruff `S608`: 58, only 30 shared | Both, side by side |
| `PINNED-ACTIONS` | 66 (django), 4 (nuxt) | zizmor: 66, 0. The 4 carry a reasoned `zizmor: ignore` ours does not read | Replace |
| `PULL-REQUEST-TARGET` | 3 (django) | zizmor: the same 3 | Replace |
| `WORKFLOW-PERMISSIONS` | 0 | zizmor: 5 (django, auditor persona), 2 (nuxt), 2 (saleor) | Replace |
| `WORKFLOW-INJECTION` | 0 | zizmor: 10 (django), 23 (nuxt), low severity | Replace, threshold to choose |
| `NON-ROOT-CONTAINERS`, `IMAGES-BY-DIGEST` | 1 and 2; 3 | hadolint: none of them | Keep |

Files, TOML, JSON, YAML and GitHub settings checks: no equivalent looked for beyond these, keep.

Speed, 4 threads, 7 runs, wall median (min–max) in seconds, load 4 to 12:

| Rules | ion | Existing tool |
|---|---|---|
| 5 Python rules, saleor | 2.68 (1.62–3.91) | ruff 0.42 (0.38–0.75) |
| `NO-ANY`, nuxt | 0.71 (0.55–0.89) | oxlint 0.22 (0.18–0.39) |
| 4 workflow rules, django | 0.51 (0.38–0.74) | zizmor 1.25 (0.72–1.87), all its audits |

Precision decides here, not speed. ruff 0.17.8, oxlint 1.99.0, zizmor 1.33.1: MIT. hadolint 2.17.0: GPL-3.0.

## 5. `ion repo fix`'s converters: keep, except the injection one

- **Pinning actions**, against pinact 5.0.2 (MIT, 2026-10-25): the same SHA wherever both acted.
  Ours uses `git ls-remote`, so no quota, and left 1 of django's 71 (a Docker digest, rightly);
  pinact leaves branches (6) and without a token hit GitHub's hourly limit: its third run pinned
  nothing. Ours 6.6–16.6 s, pinact 11–15 s. Defect of ours: one network error stops
  the whole conversion. **Keep.**
- **Script injection**, against `zizmor --fix=all`: same rewriting, and zizmor also covers inputs and
  `ref_name`. Both leave `github-script` and `shell: python`. **Both break** an expression inside
  single quotes or a quoted heredoc: the script then prints the variable's name. **Replace**, with
  those two cases left untouched and reported.
- **Dependabot cooldown**, against OpenRewrite: same result, 0.02 s against 27 to 28 s (114 s the
  first time), plus a JVM, Maven and 167 MB. Its engine is Apache-2.0, but these recipes' licence
  forbids redistributing them or offering a competing product
  (*read*, <https://docs.moderne.io/licensing/moderne-source-available-license>). **Keep.**
- ruff and lock converters already run ruff and uv. The container, compose, CI-writing and
  compressor converters were **not compared**.

## 6. Tickets

IDs given on 22 December 2026. ion-score's rows amend its existing tickets where one covers them.

1. **ion-repo#T-490, bug: `ion repo dev` crashes on a `Procfile.dev` service with its own name and port.**
   `web1: python3 server.py --port 18101` ends in `KeyError: 'web1'` (`Ports.moves()`).
   Done when: a failing test first; such a service starts on its port; a taken port is refused with
   its holder named. Effort XS, Sonnet low. Touches: `src/ion_repo/dev/ports.py`.
2. **ion-repo#T-491, task: pilot of pitchfork under `ion repo dev`, behind a switch.** pitchfork starts,
   watches, stops and logs; ion-repo keeps detection, `.env`, containers, port and URL rewriting.
   Done when: on a real Django and Nuxt project, background and foreground modes, two worktrees at
   once and a stranger's port all behave as today, on Linux and macOS; binary pinned with its
   checksum; `background.py` and `foreground.py` then removed, or the pilot rejected in
   `rejected.md` with its reason. Effort M, Sonnet medium. After ion-repo#T-490.
3. **ion-repo#T-492, task: the charter's syntax rules run by ast-grep** (takes over ion-repo#T-144's third
   box). `constant-time`, `personal-data`, `logging`, `signals`, `django-locks` become patterns,
   run in one pass; written reasons, ratchets and waivers stay in the engine, applied to its
   findings. Done when: same rule IDs and messages; same findings as today on the training repo, less
   the docstring false positives; fixtures for `personal-data`, docstrings and hidden folders
   (`--no-ignore hidden`); time before and after noted. To decide there: whether one written
   reason may cover several calls (8 lines today). Effort M, Sonnet medium.
4. **ion-score, ion-score#T-25 amended: Python rules by ruff.** `NAIVE-DATETIMES` and `NOQA-CODES`
   by `DTZ003/4/5` and `PGH004` (ours misses `# NOQA`, 145 of 153 on django); `S608` beside
   `SQL-PARAMETERS`, not instead; fixtures for `E722` and `PGH003`, both at zero here. Scores will
   move: say so in the release note.
5. **ion-score, ion-score#T-52 and T-53 amended: `NO-ANY` by oxlint.** Section 4's figures as
   evidence. Done when: `any[]` and `Record<string, any>` found, `any` in a string or comment not.
6. **ion-score, ion-score#T-41 amended: workflow rules and the injection converter by zizmor.**
   Reasoned `zizmor: ignore` honoured; threshold for low-severity `template-injection` chosen.
   With it, a **bug**: `move_to_env` breaks an expression inside single quotes or a quoted heredoc;
   test first, these cases left as they are and reported.
7. **ion-score#T-144, bug: one network error stops the whole pinning of actions.** Done when: the action
   that failed is reported and left, the others pinned. Effort XS, Sonnet low.

`ion repo ci`: kept, no ticket.
