# Done

The closed tickets of kiln, most recent first, one line each:
`- **YYYY-MM-DD** · ion-repo#T-NN · Title — what was done (branch) · opened YYYY-MM-DD`.

- **2026-12-08** · ion-repo#T-465 · The Django template breaks its own charter — `privacy/erase.py` locks commented as blocking, `test_jobs_heartbeat.py` on a frozen clock; `test_a_django_project_passes_its_own_charter` renders both worker variants and requires a clean `charter` (fix/t465-template-charter) · opened 2026-12-08
- **2026-12-08** · ion-repo#T-464 · `ion repo update` on `develop` works in a worktree, never switches the main tree — on a protected branch the update runs in `.claude/worktrees/ion-repo-update` on `chore/ion-repo-update` (dated branch when it exists), the main tree untouched; `ion repo set` and `adopt` still switch in place (fix/t464-update-worktree) · opened 2026-12-08
- **2026-12-08** · ion-repo#T-463 · A VPS project runs its own extra services, kept across `ion repo update` — project-owned `config/vps/compose.extra.yaml` joins the stack; each `config/vps/<service>/Containerfile` built from the main image (`MAIN_IMAGE`), tagged by sha, retagged, pruned and rolled back with it; extras started after `DEPLOYED` is written, one without its `env_file` skipped and said, a failing one leaves the main service recorded; ion-host#T-07 carries it (feat/t463-extra-services) · opened 2026-12-08
- **2026-12-07** · ion-repo#T-374 · Out-of-request work for a project without Celery — copier answer `worker` (`none`, `celery` for `large`), app `jobs`: Outbox published in the caller's transaction, APScheduler with jobs in the database, heartbeat read by the `scheduler` service's probe, generic day-before reminder registry; mail after `on_commit` through `mailing`; [OUT-OF-REQUEST], [OUTBOX], [IDEMPOTENCY] written for both paths (feat/t374-worker-outbox-scheduler) · opened 2026-10-30
- **2026-12-07** · ion-repo#T-411 · Django template: export and erasure of a person's data (GDPR) — app `privacy`: JSON export, erasure anonymising what must stay, registry of personal fields checked (`privacy.E001`), `erase_inactive_users` scheduled daily on the jobs queue once a retention is set; staff accounts refused, no default retention (feat/t411-gdpr-template, feat/t374-worker-outbox-scheduler) · opened 2026-11-02
- **2026-12-07** · ion-repo#T-409 · Django template: a `.ics` attached to a mail, with a display alarm — `mailing/ics.py`: RFC 5545 event in UTC from `local_to_utc`, `VALARM` 1 h before by default, stable UID with `SEQUENCE` for updates, `METHOD:CANCEL` for a cancellation, sent through the mail relays (feat/t409-ics-mail) · opened 2026-11-02
- **2026-12-07** · ion-repo#T-408 · Django template: outgoing mail that arrives — app `mailing` (migration 0001): fallback relay on the daily quota (counter per relay and Paris day, 300 then 100), site `List-Unsubscribe`, a permanent 5xx marks the address and stops retries, back-office HTML through an nh3 allow-list; rule [MAIL]; DNS and score left to ion-host#T-03 and ion-repo#T-278 (feat/t408-mail-relay) · opened 2026-11-02
- **2026-12-07** · ion-repo#T-412 · Dates and daylight saving: UTC stored, `Europe/Paris` calendar, times that do not exist — `config/timeutils.py` `local_to_utc` refusing the missing spring hour, first occurrence of the doubled autumn one; rule [LOCAL-TIME] in the generated `django.md` (feat/t412-django-timeutils) · opened 2026-11-02
- **2026-12-07** · ion-repo#T-417 · One file for the stack's versions, checked in pre-commit and CI — generated `docs/versions.md` (Python, Node.js, PostgreSQL, Redis), charter ban `stack-versions` [VERSIONS] failing when Containerfiles, compose, CI or `engines` drift from it, `charter versions` in pre-commit, full charter job in CI; tooling and framework majors left out (feat/t417-versions-check) · opened 2026-11-02
- **2026-12-07** · ion-repo#T-415 · Django template: error reporting off by default, nothing personal sent — `config/observability.py`: no `sentry_sdk.init` while `SENTRY_DSN` is empty; with one, `send_default_pii=False`, no request body, `before_send` dropping cookies, credentials headers, user, body and query string; `[ERROR-REPORTING]` rule in the generated `django.md`; tested in a generated project (feat/t415-error-reporting) · opened 2026-11-02
- **2026-12-01** · ion-repo#T-460 · Status line under 120 ms per refresh — argparse and heavy imports only when needed, worktrees, git config, tickets and the claude process scan cached, one rev-parse, one regex pass for tracked secrets; on an annski copy at load 1.7 (20 runs), 121-128 ms CPU before, 88-91 ms after, display identical (perf/t460-statusline-120ms) · opened 2026-12-01
- **2026-12-01** · ion-repo#T-459 · Playwright MCP in its own plugin, off by default — `playwright@ion-repo` (`plugins/playwright/`), listed `false` in Nuxt repos' generated settings, turned on in `settings.local.json`; a fresh annski session starts no `@playwright/mcp` nor Chromium (about 200-300 MB plus 1.4 GB saved per session) (feat/t459-playwright-own-plugin) · opened 2026-12-01
- **2026-11-26** · ion-repo#T-457 · Targeted isolated tests — `ion repo check --tests` runs only the tests of the packages a branch touched (and those importing them directly), on its own throwaway Postgres and Redis, so parallel subagents never share a database (feat/t457-targeted-tests) · opened 2026-11-26
- **2026-11-26** · ion-repo#T-456 · Tickets written for Sonnet subagents — `Session <model> <effort>`, `Touches`, `Release` lines, `## Files` and `## Done when`; releases as `releases/<slug>.md` with `Version` and `## Handoff`, migrated by `ion repo update`; `ion repo backlog [--release]` prints the map with the production version; `ion repo session` takes the model from the ticket, `--subagent` prints the `ticket` agent's brief (feat/t456-subagent-tickets) · opened 2026-11-26
- **2026-11-23** · ion-repo#T-455 · [CONSTANTS]: one naming rule for constants, checked — charter rule, three ratchets (names, duration units, shared homonyms); word order left to review (feat/t455-constant-names) · opened 2026-11-23
- **2026-11-17** · ion-repo#T-453 · The backlog as a folder: a file per ticket, a file per release — `docs/backlog/tickets/<repo>-T-NN.md` (priority as a field), `releases/vX.Y.Z.md` (each ticket line ending with its session's effort and `ion repo session` command), the index `README.md` (the project's, next free ID, releases in order) and the format in `how-to.md`; one module (`tracker.py`) reads them for session, pause, release, roadmap and the status line, a backlog not yet split read the same; `ion repo backlog` lists open tickets one line each; `ion repo update` splits a single `backlog.md`, no line lost (tried on copies of ion-repo's, ion-host's and sweep's), and ion-repo's own was split by the same conversion; a ticket session reads about 0.6k tokens where it read about 9k (feat/backlog-folder) · opened 2026-11-17
- **2026-11-09** · ion-repo#T-382 · `ion repo ci` doesn't replay `python.yml`, and its verdict still says success — a `python` planner (fix/ci-python-and-issues); a job of an ion-repo workflow left unplayed makes the verdict a failure; `ion repo check` checks the whole repo on `release/` and `hotfix/` branches, and no longer shows a success mark when it checked nothing (fix/check-scope) · opened 2026-10-30
- **2026-11-03** · ion-repo#T-392 · The announcement of `/repo:release` goes through ion-words — step 4 writes it through `/words:announce vX.Y.Z` when the `words` plugin is installed, by hand otherwise; the project's `CLAUDE.md` keeps where it goes and how it is sent (feat/t392) · opened 2026-10-30
- **2026-11-02** · ion-repo#T-418 · Tools' pieces rendered and updated by `ion repo new` and `ion repo update` — one table (`pieces` in `copier.yml`) read by `.claude/settings.json.jinja` (the `host_plugin` condition moved there, output unchanged) and by `pieces.py`; a piece laid after the template (handover: files the template dropped put back from the last commit, mode kept, nothing overwritten, its answers file written), updated three-way on a throwaway clone with all of ion-repo's answers, never recorded; a repo out of reach (private, offline) gets a note, git never prompts, files untouched; ion-host keeps its plugin only (`template` empty) while its repo is private; proven in ion-repo-sandbox `pieces-T-418/` with the `heal` piece and a machine without access, which found that a piece must read ion-repo's answers without declaring them (a `when: false` question is rendered empty by Copier's update) (feat/tool-pieces) · opened 2026-11-02
- **2026-11-02** · ion-repo#T-400 · `ion repo update` stopped by a conflict never runs the converters — `ion repo fix`'s converters now run on every update, so the `--no-template` run that follows a resolved conflict pins again; test of the two runs, both references (fix/update-conflict-converters) · opened 2026-10-31
- **2026-11-02** · ion-repo#T-394 · How a tool's piece reaches a repo ion-repo generated — decided: each tool ships its piece as a Copier-format template in its repo (`piece/`, `.copier-answers.<tool>.yml`), its skills from its own catalogue, `ion repo update` updates every piece with the same engine, ion-repo's answers passed to all; handover conversion and private repos settled; written in both references, proven in ion-repo-sandbox with ion-host's `heal` piece; the build is ion-repo#T-418 (docs/pieces-des-outils) · opened 2026-10-30
- **2026-11-02** · ion-repo#T-391 · `/nuxt:polish` leaves kiln for glaze — now `/design:polish` of ion-design, for any frontend; `/nuxt:polish` only forwards to it, `/nuxt:preview` stays (feat/polish-to-design) · opened 2026-10-30
- **2026-11-01** · ion-repo#T-404 · Tickets written `<repo>#T-NN` everywhere, the prefix from the repo's name — `ion repo tickets` (shown first, written on a yes, rerun free), offered by `ion repo update`; readers take both forms; `ion repo set name=…` moves the own prefix (feat/ticket-repo-prefix) · opened 2026-11-01
- **2026-11-01** · ion-repo#T-384 · A session start warns when another session is working on the same repo — `others.py`: running sessions written in the last ten minutes with a `cwd` in the repo or its worktrees, told to Claude at start and resume (feat/t381-t384) · opened 2026-10-30
- **2026-11-01** · ion-repo#T-381 · A long session fetches the integration branch before building on it — rule `[FETCH-FIRST]` in the generated `project.md` (feat/t381-t384) · opened 2026-10-30
- **2026-11-01** · ion-repo#T-388 · `/repo:release` publishes to PyPI from the machine when Actions is blocked — the local path, the repo's own token, no provenance said, `pypi.yml` kept (fix/t378-t388) · opened 2026-10-30
- **2026-11-01** · ion-repo#T-406 · `ion repo set name=`: the project's own code and text follow the new name, a kept PyPI name and paths stay (fix/rename-project-text) · opened 2026-11-01
- **2026-11-01** · ion-repo#T-378 · `/repo:merge` from an isolated worktree — it leaves the worktree before merging; `/repo:worktree` lists what isolation refuses (fix/t378-t388) · opened 2026-10-30
- **2026-11-01** · ion-repo#T-405 · A generated tool's releases numbered `vX.Y.Z`, never `vN` — `/repo:release`, the template, `pypi_name`'s docs and the eval say `vX.Y.Z`; the default number is semver from `v0.1.0` (fix/t405-vxyz) · opened 2026-11-01
- **2026-11-01** · ion-repo#T-396 · `version promote` crashes when run from the release worktree — the release branch is removed from the main tree, tested from the worktree (fix/promote-from-release-worktree) · opened 2026-10-30
- **2026-10-31** · ion-repo#T-397 · A skill that writes a clean prompt — `/kiln:prompt` in kiln (the way of working with Claude, not stylus's words for people): who reads it, the session's facts gathered, goal and why, context, steps, limits, done-when, output, given in one block ready to paste; triggered when antoine asks to write or clean up a prompt (feat/prompt-skill) · opened 2026-10-30
- **2026-10-30** · ion-repo#T-395 · The launch of 11 November is cancelled: the plan follows — no dated release left, ion-repo#T-03 blocked on antoine's date, the moves split into v0.4.13 to v0.4.15, every open ticket placed, the public roadmap redrawn (chore/replan) · opened 2026-10-30
- **2026-10-26** · ion-repo#T-59 · kiln-bot: the grid's fixes as a weekly pull request — kiln bot and bot.yml: kiln update then kiln fix on kiln/bot, one pull request kept up to date with the score and each commit's why, closed when nothing is left; without a token the workflow-writing commits are left out and named; score.yml comments each pull request's score change (kiln score --against); kiln set update_bot=weekly|monthly, off by default; proven on antoine-tena/kiln-bot-test (also found charter.yml's post-step failure, fixed) (feat/kiln-bot) · opened 2026-10-16
- **2026-10-26** · ion-repo#T-344 · `/kiln:pause`: a session named and its place kept, listed at the next start — kiln pause and the skill /kiln:pause: name, project, branch, next step kept; listed above the first prompt of the next session (session_start.py, paused.py) with claude --resume, dropped once resumed or its branch deleted; Claude Code's /rename and picker kept for the rest (feat/pause) · opened 2026-10-26
- **2026-10-26** · ion-repo#T-90 · kiln passes its own grid: pinned actions, least privilege, provenance, Scorecard — zizmor clean (online audits too) and run in kiln.yml, Sigstore build provenance on each release's packages attached to the GitHub Release, OpenSSF Scorecard weekly with its badge; PyPI's own attestations wait for trusted publishing (token kept by choice) (chore/own-grid) · opened 2026-10-16
- **2026-10-26** · ion-repo#T-187 · `kiln fix` shows the points each commit won — each commit body, outcome and summary line gives the points it won (Score: a → b (+n)), with ion-repo#T-170 (feat/fix-proof) · opened 2026-10-25
- **2026-10-26** · ion-repo#T-170 · `kiln fix` proves each commit: its rule closed, no other rule broken — each commit proven: detector again (fixed/partial), whole grid compared (another rule turned red = undone), any converter error caught, idempotence test over every converter (found two bugs), red commits set aside on their own branch for Claude, points per rule (feat/fix-proof) · opened 2026-10-24
- **2026-10-26** · ion-repo#T-171 · `kiln fix` works in a throwaway worktree, never in the user's tree — converters run in a throwaway worktree of the last commit (node_modules linked, .env copied), the user's tree never touched, a dirty one included; a branch of kiln fix commits taken over, any other suffixed (feat/fix-worktree) · opened 2026-10-24
- **2026-10-26** · ion-repo#T-173 · More converters: the CI and the supply chain — converters for WORKFLOW-INJECTION (event text through env, its detector now reading only scripts), LINT-IN-CI, TESTS-IN-CI, VULNERABILITY-AUDIT (workflows of their own next to a GitHub CI) and NO-TRACKED-ENV; a rule an earlier converter closed is skipped (feat/ci-converters) · opened 2026-10-24
- **2026-10-26** · ion-repo#T-159 · What ion-repo#T-126 to ion-repo#T-128 left: compose hardening, pyproject from requirements, `kiln update` — compose services hardened where they still start under podman, requirements alone turned into a uv project, an image a converter touched built, kiln update runs the converters after the template (pinned kiln workflows follow releases without conflict) (feat/fix-leftovers) · opened 2026-10-20
- **2026-10-26** · ion-repo#T-172 · The checks of `kiln fix` told apart, timed out, their log kept for Claude — `grid/checks.py`: each check run once before the first converter, a missing tool (with its install), a check already red and a timeout told apart in the summary, the green ones judging and named in each commit; a 10-minute timeout per check; checks one folder down, Django's `manage.py test`, yarn and bun, `typecheck`; a reverted converter's log kept in the git folder and its gap handed to `kiln score --roadmap` (feat/fix-checks) · opened 2026-10-24
- **2026-10-26** · ion-repo#T-185 · `kiln dev` in an adopted repo with a compose file offers its services — a repo kiln's stack does not serve, whose compose file runs its own services while kiln would run its `package.json` scripts, is offered the compose services in podman or the scripts on the machine, the answer remembered; outside a terminal a note points to `--containers` (feat/dev-compose-services) · opened 2026-10-24
- **2026-10-26** · ion-repo#T-166 · An adopted repo whose code is not in `backend/` or `frontend/` gets its stack too — `backend_dir` and `frontend_dir` in the answers (written by `kiln adopt`, kept only when not the default): CI, hooks, Claude rules, charter, Dependabot, `kiln check`, `kiln dev`, `kiln install` and `kiln contract` follow the code to the root; a generated repo renders byte for byte as before; tested for each stack at the root and for an adopted Vite app through `kiln update`; closes the rest of #59 (feat/code-at-root) · opened 2026-10-24
- **2026-10-26** · ion-repo#T-186 · Binary and non-UTF-8 files read right, GitHub settings read through `gh` — a non-UTF-8 source decoded (BOM, cp1252, latin-1) and listed, binary and minified files left out of the code rules (A30, A31); the GitHub settings of ion-repo#T-158 (M16 without required pull requests nor signatures, kiln's way merging straight into develop; M17; M29 cached a day; S09 the token stays gh's) (feat/score-reads-right) · opened 2026-10-25
- **2026-10-26** · ion-repo#T-158 · `kiln score` reads the GitHub settings when `gh` is logged in — the GitHub settings read through `gh` when it is logged in with admin rights (`grid/forge.py`), five rules (PROTECTED-BRANCH, FORGE-SECRET-SCANNING, DEPENDABOT-ALERTS, PRIVATE-VULN-REPORTING, CODE-SCANNING in trial), each gap with its settings page; unknown without access, never a failure; never read in CI, so a setting's detail stays on the owner's machine; `glab` and `tea` left to ion-repo#T-301 and ion-repo#T-316 (feat/score-reads-right) · opened 2026-10-20
- **2026-10-26** · ion-repo#T-342 · Not using an agent is not a fault: agent files out of the score — `AI-CONTEXT` an `assess` rule shown as advice, out of the score, to a repo worked with an agent (fact `agent`: a `.claude/`, `.cursor/`, `.codex/` or `.gemini/` folder); `REPO-MAP` reads `README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md` too; kiln stays at 100 (feat/agent-files-unscored) · opened 2026-10-26
- **2026-10-26** · ion-repo#T-343 · Two habits for every repo: reproduce first, a direct link for every online step — the template's `project.md` gets **[REPRODUCE-FIRST]** and **[DIRECT-LINKS]**; Claude's trailers a machine setting, `kiln set ai_trailers=disclose|never`, asked at the first `kiln install` ("choose for me": disclose), `never` empties Claude Code's `attribution` and the branch guard refuses Claude's co-author trailer; antoine's machine on `never` (feat/two-habits) · opened 2026-10-26
- **2026-10-26** · ion-repo#T-362 · `kiln doctor` calls kiln's own repo "not a kiln repo" — kiln's checkout (its `copier.yml`, `template/` and the `kiln-cli` package) reported as the template's source; a stranger's repo still warned (fix/doctor-kiln-repo) · opened 2026-10-26
- **2026-10-26** · ion-repo#T-361 · `kiln ci` speaks French in one reason — the reason of a job with services of its own in English, the one French string left in what the user reads (the others convert old files) (fix/ci-english) · opened 2026-10-26
- **2026-10-24** · ion-repo#T-38 · What the grid does not know, reported with consent — `kiln score` names the known packages no rule covers and the rules waived again and again; in a terminal it offers to tell kiln with the exact lines that leave, one issue per gap or a 👍, a prefilled link without `gh`, "never" per repo; closes #42 (feat/grid-gaps) · opened 2026-10-16
- **2026-10-24** · ion-repo#T-156 · Committed trained models tied to the code that made them — `pipeline/models.py` in the data stack writes a manifest (code hash, seed, dataset, metrics), `tests/test_models.py` fails on stale code or lower metrics, grid rule `MODEL-TRACED` (trial); closes #44 (feat/traced-models) · opened 2026-10-20
- **2026-10-24** · ion-repo#T-155 · A Streamlit or Dash front gets a deployment that fits — `deploy=vps` for a dashboard alone: its image behind Caddy, websockets, `/_stcore/health`, `deploy-frontend.sh`, no database; the Django deployment renders as before; closes #43 (feat/vps-front) · opened 2026-10-20
- **2026-10-22** · ion-repo#T-12 · Homebrew formula in the `antoine-tena/kiln-homebrew` tap — `brew install antoine-tena/kiln/kiln`; `scripts/homebrew_formula.py` writes it from `uv.lock` and the wheel on PyPI (wheels only, each pinned by its hash), `pypi.yml` pushes it at each promoted tag with the deploy key `HOMEBREW_TAP_KEY`, a tool from the tap is told `brew upgrade kiln` (feat/t12-homebrew) · opened 2026-10-16
- **2026-10-21** · ion-repo#T-162 · Save tokens without limiting Claude — compaction at 400k by default (`compact_window`, the `autoCompactWindow` setting, `claude --autocompact 1M` lifts it), status line in tokens, red once the cache has expired, `/clear` suggested after a merge, skill descriptions under 300 characters; claude.ai connectors left to each person; turned down: a smaller model or effort, a compaction at 200k, one session at a time, a release a week (feat/token-savings) · opened 2026-10-21
- **2026-10-21** · ion-repo#T-129 · What needs judgment goes to Claude — `kiln score --roadmap` (sure gaps first, then the smallest, places and proof; approximate ones "to confirm"), `--write` (backlog tickets, once each), `--rule ID` (fails while open), a false positive dismissed by a waiver on its path (grid IDs accepted by the charter), skill `/kiln:modernize` (tests first, one commit per gap, the rule ID in its body for ion-repo#T-137) (feat/roadmap) · opened 2026-10-17
- **2026-10-21** · ion-repo#T-161 · Install kiln on the whole machine, in one command — `kiln install` outside a repo (or `--machine`): the CLI as a uv tool, the catalogue and `kiln@kiln` at user scope, the machine settings, only what is missing; `kiln doctor` points to it (feat/install-machine) · opened 2026-10-21
- **2026-10-20** · ion-repo#T-126, ion-repo#T-127, ion-repo#T-128 · `kiln fix` and its first 14 converters — one commit per rule on `kiln/fix-<date>`, checks before and after, red undone, `--dry-run`, `--rule`; supply chain and CI, Python, containers and runtimes; the university copy went from 35 to 61; leftovers in ion-repo#T-159 (feat/kiln-fix) · opened 2026-10-17
- **2026-10-20** · ion-repo#T-157 · #45 and #46 credited in the v0.4.2 notes (release/v0.4.2) · opened 2026-10-20
- **2026-10-20** · ion-repo#T-46 · `kiln score` — any repo against the 40 scored rules: score out of 100 and per pillar, three gaps first, waivers apart, uncovered stacks listed, `--all`, `--json` (schema 1), `--badge`, `--online`; about 1 s on the reference repo; GitHub settings left to ion-repo#T-158 (feat/kiln-score) · opened 2026-10-16
- **2026-10-20** · ion-repo#T-125 · Grid v1 — 40 scored rules (nine drafts promoted, 25 new), each sourced and dated, with a passing and a failing example, run on local copies of both training repos: rules that can flag wrongly launch `review` or `ratchet`; 1.0 s on the reference repo (feat/grid-v1) · opened 2026-10-17
- **2026-10-19** · ion-repo#T-143 · Decide the name before the launch — antoine keeps **kiln**, after
  the facts of `docs/vision/nom.md` (Kiln-AI, two agent tools of the same name, `kiln` taken on
  PyPI and npm); the package stays `kiln-cli` · opened 2026-10-18
- **2026-10-19** · ion-repo#T-14 · Delete the old PyPI token — done by antoine: only the `kiln-cli`
  token scoped to the project remains, the one `pypi.yml` publishes with · opened 2026-10-16
- **2026-10-19** · ion-repo#T-124 · The reference repo's rules sorted on the two axes — its 108 named
  rules and 15 backend pillars, plus what lives outside its charter (operations, structure,
  tracking), read only and anonymized, merged where they repeat into 105 draft rules
  (`level = "assess"`, out of the score): each with theme, scope, regime, profiles, whether a
  script can detect and fix it, and the kiln charter rule that enforces it; `kiln grid` shows
  adopt and trial by default (feat/grid-reference) · opened 2026-10-17
- **2026-10-19** · ion-repo#T-133 · The other templates frozen while Django and Nuxt reach the top —
  said in both READMEs and at the end of `kiln new` for another stack; the end-to-end matrix
  keeps them all (docs/frozen-stacks) · opened 2026-10-17
- **2026-10-19** · ion-repo#T-146 · kiln moves the workflows' tag forward in adopted repos —
  `kiln update` (and `--all`, `--rehearse`) in an adopted repo moves only the
  `antoine-tena/kiln/...@ref` references to the latest public release, after checking each
  input against the workflow at that tag; `kiln adopt` does it at adoption, `kiln status` shows
  the quoted tag (feat/adopted-tag) · opened 2026-10-19
- **2026-10-19** · ion-repo#T-123 · The grid as data: one small file per rule, on two axes —
  `src/kiln/grid/` (format, closed lists, validation, facts of a repo, declarative detectors and
  Python checks, `kiln grid`), six `adopt` rules with sources checked on 19 October; each rule
  needs a passing and a failing example (feat/grid-data) · opened 2026-10-17
- **2026-10-19** · ion-repo#T-152 · A private repo's CI runs on the machine — answer `ci_runner`
  (`local` by default, `github` for a public repo, picked from the visibility by `kiln update`),
  `ci.yml` without push triggers, `/kiln:merge` runs `kiln ci`, the status line and the session
  start read its git note; antoine's GitHub free plan kept running out of minutes
  (feat/local-ci-private) · opened 2026-10-19
- **2026-10-19** · ion-repo#T-147 · One answer to "which kiln version" — only a release updates a repo,
  the package records the commit it is built from, `--version` says what is installed; antoine's
  machine on `v0.4.0-rc.2` from GitHub; annway's update rehearsed green with it
  (fix/version-truth) · opened 2026-10-19
- **2026-10-19** · ion-repo#T-151 · The checks run before every merge into `develop` — `/kiln:merge`
  runs the repo's checks first and reads GitHub's verdict after; antoine's global instructions
  say so, skill names of 0.4 there too (fix/version-truth) · opened 2026-10-19
- **2026-10-19** · ion-repo#T-150 · `kiln update` rehearsed on a copy first — `kiln update --rehearse`
  (and `--all --rehearse`); the public fixture `antoine-tena/kiln-rehearsal` (Java, v0.3.3-rc.2,
  lived in) rehearsed then updated by the end-to-end tests (fix/version-truth) · opened 2026-10-19
- **2026-10-19** · ion-repo#T-149 · A red check stops the release — `cut` waits for GitHub's CI of the
  release branch and tags only on green; `kiln version` and `promote` hold back a red
  candidate; the session start tells Claude of a red integration branch (fix/version-truth) ·
  opened 2026-10-19
- **2026-10-19** · ion-repo#T-148 · End-to-end tests take the user's path — every release since v0.3.0
  updated through a tool installed by uv, the template at GitHub's address (`insteadOf`); Java
  updated; 0.4 tags rendered under their names; tests out of the machine's Copier cache
  (fix/version-truth) · opened 2026-10-19
- **2026-10-19** · ion-repo#T-04 · Decide whether the adopted repo quotes kiln's workflows at a tag —
  antoine: at a tag. The reference repo quotes `@v0.3.4` (inputs and charter checked
  compatible), the tag moved by hand until ion-repo#T-146 · opened 2026-10-15
- **2026-10-19** · ion-repo#T-23 · Finish kiln in English: the changelog, then the candidate — every
  `CHANGELOG.md` entry in English, the v0.4.0 note with its breaking changes first;
  `v0.4.0-rc.1` cut with `kiln version cut`, `v0.3.4` promoted with `kiln version promote`
  (PyPI, GitHub Release); #36 closed (docs/changelog-en, release/v0.4.0) · opened 2026-10-16
- **2026-10-19** · ion-repo#T-29 · A release in two commands, announced on GitHub — `kiln version cut`
  (release branch in its worktree, changelog entry drafted from the commits, breaking first,
  numbers of the package and of the changed plugins; once the draft is rewritten: checks, tag
  `-rc.N`), `kiln version promote` (tag on the last candidate, `main`, `develop`), the GitHub
  Release made by `pypi.yml`, the plan's open tickets in `kiln version`, `/kiln:release` calls
  them (feat/release-commands) · opened 2026-10-16
- **2026-10-19** · ion-repo#T-27 · The edit hook checks only the edited file — `charter file <path>`:
  the bans on that file alone, in about 0.15 s; ratchets, floors, repo-wide bans and local
  rules left to the commit and CI; the report says how to waive (feat/edit-hook-one-file) ·
  opened 2026-10-16
- **2026-10-18** · Backlog checked against the vision of 17 October 2026 — three tickets
  (ion-repo#T-143 the name, ion-repo#T-144 faster checks, ion-repo#T-145 the benchmark), details added to ion-repo#T-123, ion-repo#T-125,
  ion-repo#T-129, ion-repo#T-30, ion-repo#T-135, ion-repo#T-136, ion-repo#T-138 and ion-repo#T-141; two ideas in reserve declined for now
  ([rejected.md](rejected.md)) (docs/backlog-vision-gaps)
- **2026-10-17** · Backlog rewritten from the vision of 17 October 2026 — kiln keeps repos up to
  date with the best practices and easy for Claude to read, Django and Nuxt first; efforts in
  Claude Code session time on the Pro plan; plan dated up to the launch of v0.5.0 on
  11 November 2026 (ion-repo#T-03); 55 tickets declined for now ([rejected.md](rejected.md)), 20 new
  (ion-repo#T-123 to ion-repo#T-142) (docs/backlog-vision)
- **2026-10-17** · ion-repo#T-52, ion-repo#T-78, ion-repo#T-92, ion-repo#T-93, ion-repo#T-101, ion-repo#T-102, ion-repo#T-103, ion-repo#T-105 · `AGENTS.md`, context
  budget, front tests, database safety, repo hygiene, licences, release notes, backups — merged
  into ion-repo#T-141, as rules of the grid · opened 2026-10-16
- **2026-10-17** · ion-repo#T-95 · `kiln why` and `/kiln:onboard` — `kiln why` merged into ion-repo#T-123
  (`kiln grid RULE-ID`), `/kiln:onboard` declined · opened 2026-10-16
- **2026-10-17** · ion-repo#T-60 · `kiln update --dry-run` and `--undo` — merged into ion-repo#T-126 (`kiln fix
  --dry-run`, the fixes on a branch of their own) · opened 2026-10-16
- **2026-10-17** · ion-repo#T-34 · A second door: kiln for the repo you already have — merged into ion-repo#T-46
  (`uvx kiln-cli score` is that door) and ion-repo#T-30 · opened 2026-10-16
- **2026-10-17** · ion-repo#T-44 · `/kiln:backlog plan` — plan mode puts every ticket in a named release,
  new tickets placed anywhere (feat/backlog-plan, feat/backlog-plan-all); reading the plan from
  `kiln version` moved to ion-repo#T-29 · opened 2026-10-16
- **2026-10-17** · ion-repo#T-31 · Neutral defaults instead of a real project's — time zone from the
  machine, `example.com` placeholders, the Java package asked (feat/template-en) · opened
  2026-10-16
- **2026-10-17** · ion-repo#T-28 · Quiet session hook outside kiln repos — no adoption offer, no
  `.claude/kiln` link, a plain backoff for update reminders (feat/plugin-kiln) · opened
  2026-10-16
- **2026-10-17** · ion-repo#T-25 · Plugin `kiln` with English skills — plugins `kiln`, `django`,
  `nuxt`, `vps` with a `renames` map, English skills and hooks, generated repos on the
  catalogue's `main` (feat/plugin-kiln); plugin versions bumped by the release moved to ion-repo#T-29 ·
  opened 2026-10-16
- **2026-10-17** · ion-repo#T-24 · Generated instructions in `.claude/rules/kiln/`, by path and by size —
  one file per topic, stack rules loaded only on their files, the root `CLAUDE.md` owned by the
  project (feat/template-en) · opened 2026-10-16
- **2026-10-17** · ion-repo#T-22 · Release v0.3.4 and promote v0.3.3 — `v0.3.4-rc.1` cut and `v0.3.3`
  promoted on 16 October (fix/first-run); `v0.3.4` is promoted by the v0.4.0 candidate (ion-repo#T-23) ·
  opened 2026-10-16
- **2026-10-17** · ion-repo#T-08 · Copier migrations for breaking releases — done another way: the
  conversions live in the tool (`migrations.py`, `renames.py`), run by `kiln update` after
  Copier (v0.3.4, feat/template-en) · opened 2026-10-15
- **2026-10-16** · ion-repo#T-26 · A friendlier `kiln new` — three questions (what you are building, size, language), the rest by default or option, `--all-questions` for the whole questionnaire; ends on the next steps and a first prompt (feat/cli-en) · opened 2026-10-16
- **2026-10-16** · ion-repo#T-09 · Tests running in the main tree during a merge — `.claude/worktrees/` in kiln's `.gitignore`, so a template copied from a dirty tree never sees the nested worktrees (fix/first-run) · opened 2026-10-15
- **2026-10-16** · ion-repo#T-06, ion-repo#T-13 · Translation and project language — merged into ion-repo#T-23 · opened 2026-10-15
- **2026-10-16** · ion-repo#T-21 · Credit #41 in the notes of the next release — line in the `v0.3.3` entry of `CHANGELOG.md` (release/v0.3.3) · opened 2026-10-16
- **2026-10-16** · ion-repo#T-20 · Bash completion (`kiln completion bash`) — PR #41 by @HarshRajSinghania, fixed up and merged, issue #40 closed · opened 2026-10-16
- **2026-10-16** · ion-repo#T-18 · Promoting a release makes `kiln update` conflict on `ci.yml` — cause confirmed (Copier's old render takes the promoted tag from `git describe`); the three-way merge is redone with the project's tag, reproduced in a test (fix/conflit-promotion) · opened 2026-10-16
- **2026-10-16** · ion-repo#T-19 · kiln has no pre-push hook — `.pre-commit-config.yaml` (ruff at commit, mypy before push), set by `kiln install` (chore/pre-push-kiln) · opened 2026-10-16
- **2026-10-16** · ion-repo#T-16 · A failed `kiln update --all` leaves a worktree that blocks the next
  run — a worktree with no change and no commit of its own is removed after the failure and
  before the next run; one with work in it is kept and named (`fix/update-reseau`) · opened 2026-10-16
- **2026-10-16** · ion-repo#T-15 · `kiln update --all` crashes with a Python traceback when GitHub is
  unreachable — Copier's git failure becomes one line in the summary, "GitHub injoignable"
  when the network is down (`fix/update-reseau`) · opened 2026-10-16
- **2026-10-16** · ion-repo#T-11 · Publish kiln on PyPI as `kiln-cli` — distribution and `kiln-cli`
  command, install source and update through PyPI, `pypi.yml` on the promotion tag, README;
  the first upload is checked by ion-repo#T-14 · opened 2026-10-16

- **2026-10-16** · ion-repo#T-01 · Promote v0.3.0, the first public release — `v0.3.1-rc.1` cut, then
  `v0.3.0` tagged on the commit of `v0.3.0-rc.1`, merged into `main`, back into `develop`;
  the internal repos moved to `v0.3.1-rc.1` (`kiln update --all`) · opened 2026-10-15
- **2026-10-16** · ion-repo#T-02 · Review PR #39 (`kiln --version`) from an outside contributor —
  reviewed with the new skill `base:contribution`, version computed only on demand (commit
  pushed on top of the contributor's), merged (`b71f91a`), issue #35 closed; credit to add to
  the next changelog entry (ion-repo#T-01) · opened 2026-10-15
- **2026-10-16** · Backlog in English: `docs/a-faire/` becomes `docs/backlog/` (`backlog.md`,
  `rejected.md`, `urgent.md`), `T-NN` tickets with a type and an opening date, skill
  `base:backlog`, status line reading both formats, old trackers converted by `kiln update`
  (`feat/backlog`).
- **2026-10-16** · "Claude Code's workshop" positioning: tagline "Make Claude Code build
  production-grade repos — and keep them that way." (README, `pyproject.toml`, `CLAUDE.md`,
  welcome subtitle), GitHub repo description and topics (`docs/positionnement`).
- **2026-10-15** · Semver in 0.x, candidates (`-rc.N`) and promotion, `interne` channel,
  `kiln version`, workflows quoted at the exact tag, actions at the workflow's commit
  (`feat/semver`); candidate `v0.3.0-rc.1` adopted by the internal repos; gitleaks and
  `workflow_call` brought up from an internal repo into the template (`feat/secrets-scan`).
- **2026-10-15** · Interface (banner, welcome screen, spinner, summary), `kiln doctor`, prefixed
  output of `kiln dev`, debt (typed status line and `charte`), command tests and pytest-xdist,
  English GitHub showcase.
