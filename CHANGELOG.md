# What's new in kiln

One entry per release, the most recent first: `## vX.Y.Z — date`, then one line per visible
change (`- …`), breaking changes first (`**Breaking**`). `kiln update` shows the entries of the
releases a project crosses; `kiln version cut` drafts the entry of the release it cuts, on the
`release/vX.Y.Z` branch, rewritten before its first candidate. Names are those of their release:
entries before v0.4.0 quote kiln's former French names.

## Unreleased
- A generated Django backend has an answer `worker` (`ion repo set worker=none|celery`): `none` below a large project, `celery` for a large one, whose rules always described it. With `none` the template ships its own out-of-request path (ion-repo#T-374): a `jobs` app with an `OutboxEvent` table written in the caller's transaction (migration `0001`), an APScheduler whose jobs live in the database, a heartbeat file that the `scheduler` container's probe (`manage.py scheduler_health`) reads, a `scheduler` service in `compose.yaml` and in the VPS stack (recreated with the backend by the switch), a registry of day-before reminders (`@reminder_source`), the nightly `privacy.retention.erase_inactive_users` once `DJANGO_PRIVACY_RETENTION_DAYS` is set (off until then), and `mailing.deferred.send_after_commit`. `django.md` writes [OUT-OF-REQUEST], [IDEMPOTENCY] (which routes need the key without a shared cache), [OUTBOX], [RETRIES], [ASYNC-HEALTH] and [SCHEDULED-JOBS] for both paths, with their limits. A medium project that already ran Celery sets `worker=celery`.
- A generated Django backend ships a `privacy` app: `export_user_json(user)` returns everything stored about one person, `erase_user(user)` anonymises the account and the rows registered for it instead of failing on a protected foreign key (an order stays, tied to `erased-<id>@erased.invalid`), and a register of personal fields per model, declared in each app's `privacy.py`, makes `manage.py check` (`privacy.E001`) and a test fail when a model gets a personal-looking field with no export and no erasure. `manage.py erase_inactive_users --older-than-days N [--dry-run]` erases the accounts not seen for N days; running it on the project's queue waits for ion-repo#T-374.
- Generated Django backends can attach a calendar event to a mail (`mailing/ics.py`, ion-repo#T-409): `attach_event`/`send_event_mail` add an RFC 5545 `text/calendar; method=PUBLISH` part with UTC times (through `local_to_utc`), a `VALARM` display reminder and a stable `UID`; an update repeats the UID with a higher `SEQUENCE`, a cancellation sends `METHOD:CANCEL` and `STATUS:CANCELLED`. Rewritten from annski's `events/ics.py`.
- Generated Django repos have `config/timeutils.py`: `local_to_utc` turns a typed wall-clock time into a UTC instant, refusing the hour skipped in spring and taking the first occurrence of the autumn hour seen twice; the rule [LOCAL-TIME] in `django.md` states it.
- Generated Django backends send mail through a `mailing` app (migration `0001`): a fallback relay takes over when the main one's daily quota is spent (counter per relay and per calendar day of the project's time zone; `DJANGO_MAIL_DAILY_LIMIT`, `DJANGO_FALLBACK_SMTP_*`), the site's `List-Unsubscribe` is set before the relay's own, a permanent 5xx refusal marks the address and ends the retries while a 4xx is retried, and HTML typed in a back office goes through an allow-list (`nh3`). The main SMTP relay is now the mailer `primary`; `default` is the router. Rewritten from annski (ion-repo#T-408).
- `ion repo dev` run by a coding agent no longer reports an Astro server as "stopped at start": Astro detached itself and left a server ion-repo did not track.
- Every generated repo has `docs/versions.md`, the table of its stack's versions (Python, Node.js, PostgreSQL), and a charter ban `stack-versions` [VERSIONS] that fails when Containerfiles, compose files, CI workflows, `.nvmrc`, `.python-version` or `engines` drift from it or from each other; `charter versions` replays it in a pre-commit hook, the `charter` CI job runs it with the rest.
- `ion repo ci` no longer sets `E2E_SKIP_BUILD=1` on the end-to-end job: it served the front job's build, made for production, so the tests called the production API. The project's e2e configuration decides whether to build.
- `ion repo update` no longer stops on `ERR_PNPM_OUTDATED_LOCKFILE` when the template changes a front dependency: the lock is brought to `package.json` before the frozen install.
- Generated front ends (Astro, Nuxt, Tauri, Vite + React) pin ESLint 10.16.0 and, where used, typescript-eslint 8.74.0: their lint chain asks minimatch 11, which fixes GHSA-g3hv-75wg-m249. In Nuxt, a pnpm override moves Nitro's `readdir-glob` to minimatch 11 too.
- Generated Nuxt front ends pin Nuxt 4.7.0 and Next ones Next.js 16.4.6, which fix their published advisories.
- A new worktree starts with warm mypy and ruff caches: `/repo:worktree` copies the main tree's `.mypy_cache` and `.ruff_cache` into it (`warm-caches.sh`), per folder and only when its `uv.lock` and tool config are identical, so a changed version or config starts cold. First `ion repo check --all` of an annski worktree, cold versus warm: 3 min 17 s versus 2 min 45 s (mypy 32.4 s versus 2.7 s, ruff 1.5 s versus 0.1 s). ESLint and the front's type check gain nothing (ESLint keys its cache by absolute path; the build info is no faster), so they are not copied (annski#T-411).
- `docs/backlog/done.md` keeps the current month only: `ion repo update` moves the closed tickets of past months to `docs/backlog/done/YYYY-MM.md`, and `ion repo backlog --archive` does the same by hand; `/repo:backlog done` runs it after each closing, and `ion repo session` still finds a closed ticket in any month (ion-repo#94).
- The `protect_files` hook lets `docs/_archive/README.md` be edited: the charter says the archive's index is kept up to date, while the hook refused every file under `docs/_archive/`. The campaign folders stay closed.
- `ion repo ci` replays an inline job whose only services are PostgreSQL and Redis (the end-to-end job), instead of skipping it: throwaway databases as for the Django job, their URLs given under the job's own `env` names (`E2E_DATABASE_URL`…), GitHub-only steps (checkout, `setup-*`, `upload-artifact`) left out, `playwright install` skipped when a Chromium is already there (and run without `--with-deps` otherwise). It runs last in its lane, after the front's build, and sets `E2E_SKIP_BUILD=1` when that build exists in the worktree. A job with any other service is still reported as not replayed.
- `ion repo ci` runs the front's lint, typecheck and unit tests (`test`, `test:nuxt`…) side by side instead of one after the other; `build` and Lighthouse still follow in series, and a job's log and its verdict note are unchanged. The run shares one budget of the machine's cores: a parallel pytest holds its workers (`-n auto`, `--maxprocesses`) while it runs, each extra front step takes one core, and a lane is never blocked (its first step always runs), so the machine is not oversubscribed and the front speeds up as soon as the back's tests are over.
- `ion repo ci` keeps the tool caches between runs, under `~/.cache/ion-repo/ci/cache/<repo>/`: mypy and ruff (`MYPY_CACHE_DIR`, `RUFF_CACHE_DIR`) and the front's `node_modules/.cache` (ESLint, build info) start warm instead of cold in each fresh worktree. A job works on a copy and the store is updated only after a green job, so a red run never writes and a cache never changes a verdict. `ion repo ci --cold` ignores them, to compare.
- The throwaway PostgreSQL of `ion repo check --tests` runs without durability (`fsync`, `synchronous_commit` and `full_page_writes` off) on a memory-backed data directory, so test databases are created and written faster. Only that container changes.
- `ion repo check --tests` on a branch runs only the tests the change reaches: the tests of each Python package holding a changed file, and of the packages whose tests import a changed module, one line saying which and why. A change to the settings, `conftest.py`, the lockfile or a shared `core/` runs the whole suite, as `--all` and a release branch do. A repo whose `ci.yml` has a Django job no longer starts the compose file's shared databases: each run uses its own throwaway PostgreSQL and Redis, so two worktrees can check at once. The front's unit tests are not part of the check, so nothing changes there.

## v0.4.17 — 2026-12-07
<!-- draft: rewrite for users, breaking changes first, then delete this line -->
- **Breaking**: Ticket and release format for agents
- **Breaking**: The backlog is a folder, a file per ticket and per release
- Keep deleted project-owned files deleted
- Django.md writes OUT-OF-REQUEST, IDEMPOTENCY, OUTBOX, RETRIES, ASYNC-HEALTH and SCHEDULED-JOBS for both paths, with limits (ion-repo#T-374)
- A scheduler container in the local and VPS stacks, probed by its heartbeat, switched with the backend (ion-repo#T-374)
- Jobs app (Outbox, APScheduler jobs in the database, heartbeat probe, day-before reminders, nightly retention erasure) and mail after commit (ion-repo#T-374, ion-repo#T-411)
- Answer worker (none or celery) for a Django backend, settable by ion repo set (ion-repo#T-374)
- Import order of mailing/ics.py and its test, as the generated project's ruff wants
- Privacy sample tables fixture safe across test modules; test of the bounced address export and erasure
- Bounced addresses of a person exported and erased with them
- Privacy sample tables created by a test fixture, the app needs no models module nor migration
- Django privacy app, export and erasure of a person's data with a registry of personal fields
- Django mailing.ics, an RFC 5545 event attached to a mail (ion-repo#T-409)
- Django outgoing mail with relay fallback, bounces, unsubscribe, sanitising
- Local_to_utc helper and its tests (spring hour refused, autumn fold=0)
- Let a .env.example.jinja template be edited; SENTRY_DSN in the Django .env.example
- Docs/versions.md, [VERSIONS] ban and pre-commit hook
- Stack-versions ban, one version per component of the stack
- Django error reporting off by default, nothing personal sent
- Keep astro attached under an agent
- E2e never reuses the front job's build
- Cached ESLint at commit
- ESLint keeps its cache
- Desktop_macos=false, Windows alone
- Lighter sidecar, Linux tests
- --tests runs the front and workspace
- CI PostgreSQL like the local one
- Flagged test scripts run in parallel
- About 120 ms CPU per refresh on annski
- No blank line ending the index
- The Playwright MCP moves to its own plugin, off by default in Nuxt repos
- Token description under the limit
- Ignore chrono unmaintained advisory
- Cache what has not changed
- Heavy test steps wait for their cores
- Optional Linux musl sidecar job
- Bump nuxt and next, move readdir-glob to minimatch 11
- Lock the front before its frozen install
- Pin eslint 10.16.0 and typescript-eslint 8.74.0 for minimatch 11
- Migrate lines with a note in brackets
- Write agy part into Session lines
- Read agy part, add --agy line
- Raise throwaway postgres connection and lock limits
- Read RERUN summary lines of -rR
- Quarantine marker in a string ignored
- Warm mypy and ruff caches at creation
- CLOCK names time-machine, not freezegun
- Time each stage, append full runs to ledger
- Test ledger and quarantine expiry
- Read, rotate and keep done/ months
- Cut done.md by month
- Allow the archive index to be edited
- Workspaces run once, by the root
- Replay the end-to-end job on the front's build
- Share one core budget between the lanes
- Run the front's read-only steps in parallel
- Keep mypy, ruff and front caches between runs
- Throwaway postgres without durability
- Allow a number repeated before a merge
- Show coverage under floor exactly
- Subagent refused by EnterWorktree
- Model from Session, --subagent brief
- Releases by name, tickets name them
- --tests runs the touched packages' tests
- Audit an npm front with npm audit
- Beta repo not late for tags off develop
- Read secrets from Bitwarden
- [CONSTANTS] naming rule
- Constant naming counters
- Tickets shown as ID_version_slug
- Ticket files carry a slug of their title
- Project oasdiff levels and ignores
- Port déclaré par le Procfile.dev
- Branche sans les mots vides du titre
- La branche porte le titre du ticket
- Branche de travail sur protected_branches
- A repo without charter.toml skips the charter instead of failing
- A breaking job, no route broken against main's schema (oasdiff)
- Protected_branches replaces develop, its default, beside main
- Protected_branches, guarded like develop
- One module reads tickets and releases, a folder or the former file
- Put the person's messages on the right on request
- Stop forcing the debrief output style
- Keep plugin scripts valid on Python 3.11
- --renew keeps the waived paths
- Ion repo set takes backend_dir and frontend_dir
- An npm front adopted earlier gets node_manager
- Update an npm front with npm, not pnpm
- On a repo already on GitHub, make develop, protect main and develop, Dependabot
- An adopted npm front keeps npm in its rules, CI and ion repo ci
- Lock and sync a front with the manager of its lock, never pnpm over npm
- Show near-miss clones too, jscpd --similarity at --min-nodes 80
- Judge a commit on the branch switched to earlier in the command
- Sessions open at low effort by default
- Judge the branch's new duplicated code before merging
- Ion repo clones shows the branch's new duplicated code
- Sessions named, effort chosen
- Print the line opening a session
- Install before pnpm outdated
- Preview logs in on the target's origin
- A Tauri app's dependency audit passes Tauri's Linux-only gtk-rs advisories
- A Tauri app's README says its window opens by itself
- Tauri desktop app, Rust core and React front
- **After updating**: set the budgets of the constant-* ratchets to what charter --detail shows, then lower them.

## v0.4.16 — 2026-11-10
- Nuxt sites ship a Content Security Policy and security headers.
- CI audits every committed `Cargo.lock`, and replays `python.yml` with its tests.
- `ion repo ci` gives no green verdict on checks it did not play.
- The debrief closing message leaves long checks to the release and no longer asks for one session per project.
- Fixes: `ion repo dev` sees servers that pnpm 10 starts in their own process group; `ion repo set` repairs a stale command; session start offers `ion upgrade` when `ion` is too old; `/nuxt:preview` says how to add Playwright; README and motion guidance match the stack.

## v0.4.15 — 2026-11-08
- **Breaking**: a repo's waivers file is now `waivers.toml`: `ion repo update` renames `kiln-waivers.toml` with its history and follows the project's mentions of it. If both files exist, `charter` reports it as an error to settle by hand.
- A website gets the plugins of its crafts: `design`, and in the studio's repos `words` and `media`. `ion repo update` adds them to a repo that keeps its own settings, without removing anything. The other tools' catalogues lose their `ref: main`, which registered ion-host under its old name `hearth` and ion-learn under `grog`.
- `ion repo set license=MIT` writes `LICENSE`, a License section in the README and the license in each `pyproject.toml`; empty by default.
- `ion repo dev` moves a server whose port is taken to the next free one and points the other servers at it. A `Procfile.dev` line, which cannot be told a port, is still refused.
- Session start asks one question for every update waiting (the ion-repo tool, the other Ion tools, the repo) instead of up to three.
- `/repo:skill` writes and sharpens an Ion tool's skill, without starting a session unless you ask for its eval loop. `/repo:prompt` writes its prompts to a temp file and gives a Claude Code session's prompt as the command that opens it.
- The Ion logo in flight replaces the stone kiln in the banner, the session-start notice and the README.
- ion-repo keeps its files in `~/.config/ion-repo`, `~/.local/state/ion-repo` and `~/.cache/ion-repo`, and its git keys become `ion-repo.update-check`, `ion-repo.branch-guard` and `ion-repo.rtk`. kiln's folders move at the first read, and its keys are still read.
- Fixes: Astro sites get `sharp`, without which `astro:assets` failed at build; `/repo:statusline` previews a whole sample session without wrapping, and one-hue palettes are brightest when urgent; an ion-repo installed from its checkout reinstalls itself when its dependencies lag.

## v0.4.14 — 2026-11-03
- **Breaking**: the `kiln` and `kiln-cli` commands are gone: type `ion repo` (or `ion-repo`). The last `kiln-cli` already moved its testers; a late tester's `kiln-cli` tool is still replaced at session start.
- **Breaking**: the `vps` plugin leaves ion-repo for ion-host's `host` plugin: `/vps:deploy`, `/vps:prod-logs` and `/vps:prod-dump` become `/host:deploy`, `/host:prod-logs` and `/host:prod-dump`. `ion repo update` gives a repo with `deploy=vps` ion-host's catalogue and `host@ion-host` in place of `vps@ion-repo`.
- **Breaking**: `/nuxt:polish` moves to `/design:polish` of ion-design, for any frontend; `/nuxt:polish` forwards to it, or gives the commands that install it. `/nuxt:preview` stays.
- **Breaking**: backlog tickets are written `<repo>#T-NN`, prefixed with the repo's name. `ion repo tickets` converts a repo's tracking (shown first, written on a yes), `ion repo update` offers it, and `ion repo set name=…` moves the prefix; readers take both forms. `backlog.md` and `done.md` are now the project's own: a template change no longer conflicts with them.
- Session start offers `ion upgrade` when other Ion tools installed on the machine are behind their source (`ion outdated`: a tool from GitHub behind its `develop`, one from PyPI behind its release), then a restart of Claude Code; at the same pace as an ion-repo update.
- The chat gets a colored bar beside each message, under each one's name with the time: blue for you, Claude's color for Claude, gray for a task or another session. `/repo:color` and `/repo:names` change them, `/repo:statusline` the status line's style and palette, and `/repo:look` all three in one form, asked once at session start and again at each novelty.
- Status line: twenty-nine palettes, among them one-dark to zenburn and palettes of a single hue, `chat` in the chat's colors, color-blind safe levels under the `-daltonized` themes, chosen per machine (`ion repo set statusline_palette=…`) and offered by their four colors; the machine-wide token total is gone.
- Session start tells Claude of another session at work on the same repo, which then goes on in its own worktree.
- The `debrief` output style closes each piece of work with Done, Critical, To do and Blocked; it is also a plugin of its own.
- `ion repo new` and `ion repo update` lay and update the other Ion tools' pieces (ion-host's, ion-secure's…), from one table; the converters run on every update, after a conflict too, and a renamed project takes its file names, code and text along.
- `/repo:release` announces through `/words:announce` and publishes from the machine when GitHub Actions is blocked; `pypi.yml` publishes by trusted publishing when no PyPI token is set; a generated tool's releases are numbered `vX.Y.Z`.
- Fixes: `/repo:merge` leaves an isolated worktree before merging; fetch before building ([FETCH-FIRST]); the merge into `main` skips the changelog entry's markers; ion-score comes from PyPI.
- **After updating**: run `ion repo tickets` if the update had nobody to ask.

## v0.4.13 — 2026-11-03
<!-- readme: unchanged: one fix of the status line on macOS, nothing the READMEs describe -->
- The status line shows on macOS again: Claude Code ran it with the machine's `python3` (3.9 or 3.13 on macOS), too old for the script, which stopped at once and left the line empty. It now runs on ion-repo's own Python.
- **After updating**: run `ion repo install --machine` so the status line runs on ion-repo's Python (it stayed empty on macOS).

## v0.4.12 — 2026-11-01
<!-- readme: unchanged: two fixes of the move from kiln, nothing the READMEs describe -->
- `kiln` says that it is now `ion-repo` once on a machine, no longer on every run.
- The Homebrew formula keeps the `kiln` alias: after `brew upgrade kiln`, the `kiln` command still works.

## v0.4.11 — 2026-11-01
- **Breaking**: kiln becomes `ion-repo`, typed `ion repo`, its plugin `repo` in the `ion-repo` catalogue (`/repo:…` skills, the old `/kiln:…` ones forwarded). `ion repo update` converts a repo's names and files.
- **Moving to Ion**: this is the last `kiln-cli`. At its first run as a uv tool it installs `ion-sh` (the `ion` command) and `ion-repo` from PyPI, removes itself and moves the Claude Code catalogue. `kiln-cli` stays on PyPI, with no further release.
- `/repo:prompt` writes a clean prompt, ready to paste, for a session, a subagent or another model.
- The end-of-work report has one format, the `debrief` output style, and the skills' reports follow it, the next backlog tickets included. A skill of the Ion family frames its answer with rules drawn by `ion repo frame`.
- `ion repo eval-skills` runs the skills' trigger evals. A repo marked `.ion-repo-frozen` stays out of the commands over all repos. `plugin_name` names a generated tool's Claude plugin, without the `ion-` prefix; a renamed project's package and plugin folders move with what it made of them.
- `/repo:merge` updates the repo's installed Claude Code plugin after the push.
- A private repo publishes on PyPI: GitHub refuses it build provenance, which no longer stops the publication. A new project's first commit passes. `ion repo version promote` no longer crashes when run from the release worktree.
- **After updating**: run `ion repo install --machine` once on each machine, so that its Claude Code catalogue moves from kiln to ion-repo.

## v0.4.10 — 2026-10-30
- **Breaking**: the four sizes get plain names, `tiny`, `small`, `medium` and `large`, instead of `spark`, `ember`, `flame` and `blaze`. `kiln update` renames a repo's size by itself; `--size` and `kiln set size=` still read the old names, with a warning.
- **Security**: the Next template moves to 16.4.3, out of GHSA-673q-mjm6-r5xr and GHSA-2464-fhr4-w9xw (unauthenticated remote code execution) and GHSA-p3m5-59mp-jv5r (denial of service) of Next 16.4.0. `kiln update` brings it to a repo.
- `kiln score` sees every gap wherever the code lives: code at the root as well as in `backend/` and `frontend/`, compose services, a loose `requirements.txt`, the repo's GitHub settings (read through `gh`, cached a day), binary and non-UTF-8 files read right, agent files left out of the score. The tests and linters of every common stack are recognized, and a language not scored yet is named beside the score.
- `kiln fix` converts more, safely: the CI (actions pinned to a commit SHA with their version in a comment, read-only workflow tokens, Dependabot for every ecosystem found), a tracked `.env`, a `requirements.txt` turned into a uv project, compose services hardened where they still start, an old runtime and an old Debian moved together. Each converter runs in a throwaway worktree, after the template, and is judged by the repo's own checks (found, timed out, told apart); a converter that breaks them is reverted, and a second run changes nothing.
- kiln-bot: `kiln bot` runs on a `kiln/bot` branch and opens a weekly pull request, with the score on each pull request; each commit it brings is proven first and says what it was checked with. Without a token allowed to write workflows, the commits that would touch them are left out.
- kiln's own workflows and actions pass zizmor, releases carry build provenance, and OpenSSF Scorecard runs every week. Gitleaks scans the checked commit only.
- `kiln set pypi_name=<name>` publishes a command-line tool on PyPI from its tag (with a token or trusted publishing); kiln itself is also published as `keramos-kiln`. A command-line tool can ship its own Claude Code plugin.
- `/kiln:resize` moves a repo up or down a size, and shows what the new size brings or removes before the merge.
- `kiln pause` and `/kiln:pause` keep a session's place, listed with the command that resumes it at the next session start. A session started outside any repo is told which repos lie below it and where to restart.
- Deployment with `deploy=vps`: a server shared with other projects, containers that run under Ubuntu 26.04, the first deployment and Caddy's log owner fixed, Caddy's health probe under the API's name, an SMTP mailer in production, the project's own favicon kept.
- `kiln update --all` shows one line per repo, its output in a log, checks a whole update only and leaves frozen repos alone; `--rehearse` refuses a repo not under kiln before cloning it; a template's conflict stops the update before the dependencies read it, and the hint says to commit before `--no-template`.
- `-V` and `-v` print the version; a command's `--help` is drawn like the home screen; the spinner shows the time elapsed; names are proposed when none is given; `kiln completion` defaults to bash.
- The stack's front runs through its lock's package manager (`npm ci` in an npm folder, no stray `pnpm-lock.yaml`), and an adopted front through its own scripts. A DRF repo exports its schema with drf-spectacular. A dirty tree names its files.
- `.claude/` is laid out like PostHog's, plans in `.claude/plans/`; project rules name only the stack a repo has; `ai_trailers` sets whether Claude's commits say Claude helped. On `develop`, kiln opens its work branch itself, and the branch guard lets a repo's first commit through.
- The status line shows the exact context in k, the tokens used since the first session, and hides the cache when it is fine.
- `NON-ROOT-CONTAINERS` fails again on an image ending on `USER 0:0` or `USER root:root`.
- Ruff 0.17. CODEOWNERS only from a team of two. Charter fixes: `charter.yml` and `django.yml` no longer fail on setup-uv's post step, `WORKFLOW-INJECTION` reads only scripts, SQL formatted around quotes of the other kind is caught, Python rules read the code and not the examples in its strings, and the checks type what mypy is set for.

## v0.4.9 — 2026-10-26
<!-- readme: unchanged: a fix, no new command nor option -->
- `kiln ci`, `/kiln:worktree` and kiln's reusable GitHub workflows (`pnpm.yml`, `api-contract.yml`) skip the dependencies' build scripts that `allowBuilds` does not list too, instead of failing with `ERR_PNPM_IGNORED_BUILDS` (pnpm 11+), as `kiln install` does since 0.4.8.

## v0.4.8 — 2026-10-26
<!-- readme: unchanged: a fix, no new command nor option -->
- `kiln install`, `kiln check`, `kiln dev` and `kiln update` no longer fail with `ERR_PNPM_IGNORED_BUILDS` in a front whose `pnpm-workspace.yaml` does not list its dependencies' build scripts under `allowBuilds` (pnpm 11+): those scripts are skipped, as in generated repos, and pnpm names them.

## v0.4.7 — 2026-10-26
<!-- readme: unchanged: a fix, no new command nor option -->
- `kiln install` and `kiln check` no longer fail with `ERR_PNPM_NO_LOCKFILE` in a repo whose front has no `pnpm-lock.yaml`: pnpm installs without `--frozen-lockfile` and creates the lockfile, to commit.

## v0.4.6 — 2026-10-24
- `kiln adopt` brings an existing repo to the level of `kiln new`: `CLAUDE.md`, the Claude rules, the size's charter, pre-commit hooks, the CI calling kiln's workflows and the backlog, for the stack it finds in `backend/` and `frontend/`. Nothing the repo has is overwritten: those files, and its code folders, are kept under `kept` in `.copier-answers.yml`, and `kiln update` then keeps the repo current like a generated one (#59).
- A repo adopted before 0.4.6 is completed by running `kiln adopt` again on a work branch, to lay the rest of the template; until then `kiln update` only moves its workflows' tag, and says so.
- A Vite + React front, for `kiln new --frontend vite-react` and for adoption: Vite 8, React 19, Tailwind, Vitest, strict `tsc`, its Claude rules and CI.
- A Streamlit or Dash front deploys to your own server with `deploy=vps`: its image behind Caddy (websockets included), switched and rolled back by `scripts/ops/deploy-frontend.sh`, no database to run (#43, thanks @darnak69).
- Data projects tie committed trained models to their code: a manifest per model (code hash, seed, dataset, metrics), tests that fail when the code moved on or the metrics drop, and the grid rule `MODEL-TRACED` (#44, thanks @darnak69).
- `kiln score` names what the grid does not cover yet (Celery, SQLAlchemy, React…) and the rules waived again and again, then offers, in a terminal, to tell kiln with exactly those lines: one issue per gap, a 👍 when it is already open (#42, thanks @darnak69).
- `kiln dev` refuses to start a server whose port another process holds, and names that process or the worktree running it (#60); it installs a folder's missing Node dependencies before running its scripts.
- The tool update moves the kiln plugin to its new version too, instead of leaving the old one installed (#58, thanks @NathanBarrachin).
- An adopted repo runs the dev scripts of a `package.json` the stack does not serve, and follows kiln's `develop` on the beta channel; pnpm's postinstall runs even when an install has nothing to add; the grid counts `.test.tsx` files as tests.

## v0.4.5 — 2026-10-23
- Generated repos run GitHub's CI only on `release/**` branches (and by hand), no longer on each push: a merge into `develop` runs the fast linters on the files it changed, the release runs everything. `kiln check` looks at the branch's changed files only. `kiln update` brings the new `ci.yml`.
- Claude Code sessions stay cheaper: generated repos compact at 400k tokens (`kiln set compact_window=…`) and leave claude.ai connectors to each person; the status line shows the context in tokens, turns it red once the prompt cache has expired, and refreshes every 5 seconds; `/kiln:merge` suggests `/clear` only when it saves something.
- `kiln fix --rule DEAD-CODE` and `--rule UNUSED-DEPENDENCIES` (trial rules, out of the score): dead code and unused dependencies removed, each removal proven by the repo's checks.
- kiln installs with Homebrew: a formula is pushed to the tap at each release, every package pinned by its hash.
- `kiln dev` offers the front alone, on its own `.env`; `.env.dev` overrides `.env` on the machine.
- `kiln update` turns an adopted repo's `docs/a-faire/` into its backlog, as in generated repos.
- `kiln dev` sees a server listening on IPv6 only, such as Nuxt on macOS (#54, thanks @NathanBarrachin).
- `kiln check` and `kiln install` no longer crash in a repo without `backend/.env.example` (#55, thanks @NathanBarrachin).
- `kiln install` installs pre-commit's hook only when the repo has a `.pre-commit-config.yaml`, so commits keep working in an adopted repo (#56, thanks @NathanBarrachin).
- `kiln install` without Claude Code installed no longer fails on the plugin catalogue: the status line waits for the next run.
- A Streamlit or Dash front can no longer be deployed to Vercel, and nothing generated cites a deployment that does not exist (part of #43).
- Fixes: a waiver limited to paths lifts a rule that scans the whole repo (#57); `kiln set` keeps a value such as `a : b` as text, stops on conflicts, and a machine-only key set in a repo goes to the machine; `kiln doctor` gives the right install hint on macOS; no `kiln update` offered when the integration branch already has it; new generated files are exempt from the charter; containers of a killed `kiln check` are removed.

## v0.4.4 — 2026-10-21
- **Breaking**: `kiln check` no longer runs the test suites (pytest, Maven tests): lint, types and charter only, so a merge stays fast; `kiln check --tests` runs them, and the release runs them all (`kiln ci`). Nothing to convert.
- **Breaking**: `kiln dev` runs in the background and gives the terminal back once each server answers; `--foreground` keeps the old interleaved output until Ctrl+C. Nothing to convert: a script that relied on it adds `--foreground`.
- `kiln dev` runs the code you edit on the machine and what you never edit in podman: the compose's `db`, `postgres` and `redis` are restarted with their data and waited for (health check) before the servers, and before `kiln check` and the migrations of `kiln install`. A folder's `Procfile.dev` adds processes, one `name: command` line (a Celery worker, a scheduler). From three processes on, a terminal asks what to run (everything, as last time, or one by one) and `--only django,nuxt` answers without asking; then kiln offers to follow the logs. `kiln dev status`, `kiln dev logs [service] [-f]` and `kiln dev stop`, which keeps the databases another worktree of the repo still uses. `--containers` finds the compose where it is (`config/local/compose.yml`).
- A Django project under podman develops on its compose's PostgreSQL, as in production, on a port drawn from its name: two projects never fight over 5432.
- Every Claude Code session, after `/clear` and compaction too, is reminded to ask whether a failure comes from kiln, even when it shows up elsewhere, and to fix it in kiln or report it with `/kiln:report` ([REPORT-TO-KILN]).
- `kiln score --roadmap`: the gaps no converter closes, sure ones first, each with its why, its places and its proof; `--write` turns them into backlog tickets, `--rule ID` proves one closed, and the `/kiln:modernize` skill works through them, tests first, one commit per gap. A waiver with paths dismisses a false positive for good.
- Generated repos pass kiln's own grid: actions and workflows pinned by SHA, Dependabot with its cooldown, read-only workflow tokens, images by digest on Debian 13, non-root hardened compose services, OSV-Scanner for Maven.
- `kiln install` outside a repo (or `--machine`) sets up kiln for the whole machine: the command, the plugin and its settings. A command typed in a terminal offers the newer release of the machine's channel, at most once a day.
- `kiln update` moves an adopted repo off kiln's 0.3 names (`charte.toml`, the `charte` command, the old workflows and their inputs), keeping its own rule identifiers.
- `kiln check` runs as the CI does: Django tests on the CI job's throwaway PostgreSQL and Redis, mypy through `charter types` when the charter declares it, pnpm dependencies installed as the lockfile says, a venv moved with its repo reinstalled.
- `kiln score` names the stacks it only knows by their sources (.NET, Java, PHP) and says when the score rests on universal rules only.
- Fixes: a hardened Astro container starts; the status line knows a front deployed by the Vercel CLI; `kiln fix --dry-run` accepts a tree with changes.
- **After updating**: in a Django project under podman, copy the DATABASE_URL line of backend/.env.example into backend/.env to develop on the compose's PostgreSQL.

## v0.4.3 — 2026-10-20
- `kiln fix`: every gap a script can close, closed on a work branch `kiln/fix-<date>`, one commit per rule with its why and source. Your checks run before and after each converter; one that turns them red is undone and reported, and a repo without tests is fixed anyway, each commit marked unverified. `--dry-run` shows the plan and the diff, `--rule ID` takes one rule, and the score before and after closes the run.
- Fourteen converters to start: actions pinned by commit SHA, a 7-day cooldown on updates, Dependabot for every ecosystem found, read-only workflow tokens, gitleaks, a minimal CI, obsolete backports removed, loose `requirements.txt` compiled to exact versions by uv, ruff with its safe fixes, `@ts-expect-error`, images pinned by digest, Debian 13, a non-root user, Node and Python moved off their end of life. Those that reach the network say so first.
- Fixes: `kiln version cut` no longer tags a release whose cut stopped on a conflict before its changelog entry was drafted; the README's `kiln update` image is drawn from the right notes.

## v0.4.2 — 2026-10-20
- `kiln score`: any repo, made by kiln or not, measured against the grid in about a second, offline and without a token. A score out of 100 and one per pillar, the three gaps to close first, then each gap with its reason, where it is, its source and what closes it; waived rules shown apart, stacks the grid does not cover listed at the end. `--all`, `--json` (schema 1), `--badge` for a README, `--online` for fresh end-of-life dates.
- Grid v1: 40 scored rules, up from 6. CI and workflows (token permissions, untrusted input in scripts, `pull_request_target`, tests, linter, vulnerability audit, secret scan), containers (images by digest, current Debian, hardened compose services, health checks), Django settings (`DEBUG`, `SECRET_KEY`, `ALLOWED_HOSTS`), Python and TypeScript standards, runtimes past their end of life. Each one sourced and dated, and run on two real repos for false positives: those that can flag wrongly are `review` or `ratchet`. A `requirements.txt` pinned to exact versions now counts as locked.
- `kiln dev` runs a Java API next to its front.
- The session start no longer calls a CI red when GitHub never started its jobs (billing, spending limit): it says there is nothing to fix in the code, and that `kiln ci` replays it on the machine (#45, thanks @NathanBarrachin).
- `kiln update` from 0.3 keeps the outline of the instructions it carries over: their headings sit under the carried-over part, and a line added to a generated section keeps its heading (#46, thanks @NathanBarrachin).
- Fixes: generation is one line in a terminal like every other step; a long panel line wraps instead of being cut; release notes show code in colour; `kiln version cut` redraws the README's images of the release.

## v0.4.1 — 2026-10-19
- A private repo's CI runs on the machine: new answer `ci_runner` (`local` for a private repo, `github` for a public one, picked from the repo's visibility by `kiln update` when missing). In `local`, `ci.yml` has no push trigger (no GitHub minutes spent), `/kiln:merge` replays it with `kiln ci`, and the status line and the session start read its verdict; `kiln set ci_runner=github` brings it back on each push.
- `kiln grid`: the practices kiln holds as the best, one small TOML file per rule, each with its why, its sources checked and dated, its level (adopt, trial, assess, hold), its regime and how it is detected. Six rules to start (lockfiles, pinned actions, dependency updates and their cooldown, non-root containers, no committed `.env`), and 105 assessed drafts drawn from the reference repo (`kiln grid --level assess`).
- In a repo brought under kiln by `kiln adopt`, `kiln update` moves the references to kiln's workflows to the latest public release, after checking each input against the workflow at that tag; `kiln adopt` does it at adoption, and `kiln status` shows the tag an adopted repo quotes.
- `kiln new` says when a stack is frozen: Django and Nuxt are complete, the other stacks stay generated and tested, without new grid rules for now.
- Both READMEs now describe everything kiln offers (every command and option, every `kiln set` key, plugin, skill, hook and reusable workflow), checked by kiln's tests at each change; `kiln version cut` moves the version they quote and refuses a release whose READMEs did not change. Generated repos get the same rule: the README follows each change in its branch.
- Fixes: `kiln version cut` carries the candidate still open into the next release; a deprecation now fails kiln's tests (an escape in `copier.yml` had slipped through).; `kiln dev` runs the API of a Java backend that has a front (its jar, rebuilt at each start), and every server it starts receives the `.env` of its folder

## v0.4.0 — 2026-10-19
- **Breaking**: kiln speaks English. `kiln update` converts a generated project in one go, and the names of 0.3 are still read until the next minor.
- **Breaking**: the template's questions are in English (`size`, `name`, `owner`, `team`, `project_type`…); `kiln update` hands Copier the new names and still reads the old answers.
- **Breaking**: the charter is in English: `charte.toml` becomes `charter.toml` (bans, ratchets, floors) and rules take English identifiers. `kiln update` rewrites the file with its budgets and the project's own rules, and the rule identifiers cited in waivers and in the code; an adopted repo keeps its `charte.toml`, read under its French names, and `charte` stays an alias of the `charter` command.
- **Breaking**: commands and options in English: `contrat` → `contract`, `set --poste` → `set --global`, `ci --sauter/--sans-pousser/--garder/--statut` → `--skip/--no-push/--keep/--status`; the old names still work, with a warning.
- **Breaking**: kiln's instructions for Claude move to `.claude/rules/kiln/`: the project and charter rules always loaded, each stack's rules only when Claude touches its files, production and browser security rules from the `ember` size on. The root `CLAUDE.md` now belongs to the project; `kiln update` carries over what the project added to the old one.
- **Breaking**: plugins renamed: `base`, `pile-django`, `pile-nuxt`, `vps-podman` become `kiln`, `django`, `nuxt`, `vps`, with English skill names (`/kiln:merge`, `/kiln:release`, `/kiln:cleanup`, `/kiln:review`, `/kiln:update`, `/kiln:adopt`, `/kiln:report`…). The catalogue moves existing installs to the new names, and the former hook and status line paths keep working.
- **Breaking**: reusable workflows `charter.yml`, `security.yml` and `api-contract.yml`, with English inputs; `charte.yml`, `securite.yml` and `contrat-api.yml` stay as relays, and the old inputs are still accepted. The `kiln ci` note starts with `kiln ci: success` or `kiln ci: failure`; notes of 0.3 are still read.
- **Breaking**: machine settings and status line styles in English (`channel=internal`, `plain`, `band`, `classic`…); the old keys and values are still read in `config.toml` and accepted by `kiln set`.
- `kiln new` in three questions (what you build, the size, the team's language), then the next steps; `--all-questions` for the whole questionnaire.
- Generated code, comments, scripts and workflows in English; what users read (pages, messages, README) follows the project's language.
- The hook after each edit checks the edited file alone (`charter file`, about 0.15 s), and says how to waive a rule; ratchets and floors run at commit and in CI.
- At session start, kiln's logo shows the new release and its main changes above a shorter update question.
- `kiln version cut` and `kiln version promote`: kiln's own release in two commands, with a GitHub Release for each promoted version.
- Only a release of kiln updates a repo: a kiln installed from a checkout ahead of its tag (or with changes, or from a branch) is refused by `kiln update`, `new` and `adopt`, with the command that installs the release, instead of mixing its code with an older template. `kiln --version` says what is installed, not what the checkout became since, and the session start replaces such a tool by the release.
- `kiln update --rehearse` plays the update on a throwaway clone with its checks and only reports, the repo untouched; `kiln update --all --rehearse` does it for every repo.
- At session start, Claude is told when the last CI of the integration branch is red, to say so before any new work.
- `/kiln:merge` runs the repo's checks before merging and reads GitHub's verdict on the merge.
- `kiln update` opens a ticket for what only the team can complete after an update (`After updating:` in a commit), and a backlog ticket can be reserved for one GitHub account.
- `kiln version cut` waits for GitHub's CI of the release branch and tags only on green; `kiln version` and `promote` hold back a candidate whose CI is not green; a fix of a candidate bumps the plugins it touches.

## v0.3.4 — 2026-10-16
- The template is never newer than the installed tool: `kiln update` applies the installed kiln release (conversions from one release to the next live in the tool), refuses to take a repo back to a release older than its own, and says when a newer release is out.
- `kiln new` without `gh`, or outside a terminal without a login, creates the project locally, and `kiln publish` creates the GitHub repository afterwards. The default owner comes from the machine's settings or from the account logged in to gh; a project without a team has neither CODEOWNERS nor a "Team" section.
- The generated CI looks for secrets through the `secrets.yml` workflow (gitleaks pinned and verified, without the license gitleaks-action requires for an organization); `kiln ci` replays it with the machine's gitleaks.
- `kiln` answers in 0.12 s instead of 0.5 s (commands imported on demand); the generated README installs kiln from PyPI.
- Reliability: end-to-end tests (each framework generated, installed and checked; a project of the previous releases updated without conflict), run on every release branch; kiln's CI on macOS too.

## v0.3.3 — 2026-10-16
- `kiln completion bash`: completion script drawn from kiln's commands and options, enabled by `eval "$(kiln completion bash)"` in `~/.bashrc` (#41, thanks @HarshRajSinghania).
- `good-first-issues` skill: keeps a few beginner issues open on GitHub, drawn from the backlog and reserved for outside contributors.
- Fixes: `kiln update` no longer stops on a conflict in `ci.yml` after a release is promoted (only the `@<tag>` of kiln's workflows differed); `base:worktree` no longer trips on a repo without a `.env` file; updating a kiln installed from a folder also removes the former `kiln` tool.

## v0.3.2 — 2026-10-16
- `kiln adopt` makes an existing repo follow kiln, without regenerating it; the `adoption` skill sorts out with the user what the charter finds there, and the session start offers it in a repo of one's own that does not follow kiln yet.
- Charter waivers in `kiln-waivers.toml`, with a reason and a deadline that grows at each renewal: `kiln waive` adds, renews or lists them, `kiln update` spares frozen files and says what it would have changed, `kiln status` counts each repo's.
- `relecture` skill: a branch's commits and diff reviewed and tidied before the merge (`fusion` runs it), the whole repo before a release (`version` runs it); the `garde-branche` hook refuses a commit message signed by Claude.
- kiln's questions at session start follow a common policy: each "no" spaces out the next one, each "yes" brings it closer.
- `kiln --version` (#39, thanks @SakarPaisen, first outside contribution).
- Fixes: `kiln update --all` says "GitHub unreachable" in one line instead of a Python traceback, and a failed run no longer blocks the next one with a worktree left empty.

## v0.3.1 — 2026-10-16
- **Breaking**: work tracking moves to English, `docs/a-faire/` becomes `docs/backlog/` (tickets `T-NN`, skill `base:backlog` instead of `base:a-faire`); `kiln update` moves the old folder.
- Numbering like Claude Code: in 0.x, each release bumps the patch, breaking ones included; the minor only moves for a milestone (`kiln version --minor`). A release is promoted as soon as the next one is ready as a candidate, without a waiting period.
- kiln installs from PyPI: package `kiln-cli` (the command stays `kiln`), published at the tag of each promoted release; `kiln doctor` and `maj-kiln` offer the update that way.
- New skills: `report-to-kiln` (a defect of kiln met in a repo becomes an issue or a PR, posted only with the user's consent), `token` (a service's token in `.<service>/`, pasted without showing), `contribution` (handling an outside contributor's PR).
- The generated CI runs gitleaks and can be called by other workflows (`workflow_call`).
- Status line: four styles in kiln's colours, in English (`kiln set statusline=…`), session name, RAM and busy cores.
- Fixes: `kiln doctor` offers the update at the release's tag, `kiln status` template column wide enough.

## v0.3.0 — 2026-10-15
- First published release. Semver in 0.x: a release first comes out as a candidate (`-rc.N`) for machines on the `interne` channel, then is promoted when the next one is ready and it has held for three days; `kiln version` says where the candidates stand.
- Projects quote kiln's workflows at the exact tag they start from; `kiln update` moves it forward and shows what is new in each release crossed. The session-start hook offers the tool, then the repo, at each release.
- `kiln status` says which release each repo starts from (`f611f82 → v0.3.0`); `kiln set canal=interne` (machine setting) follows the candidates.
- New interface: laughing kiln as a banner, sectioned welcome screen, spinner and duration for each external command, boxed recap of the steps; no colour outside a terminal, `KILN_VERBOSE=1` for the full output.
- `kiln doctor`: diagnosis of the machine and the repo, each problem with the command that fixes it.
- `kiln dev`: servers' output interleaved, prefixed by service in colour.
- `kiln update --all` merges each repo whose checks pass directly, without a PR.
- Java backend (Maven), `maj-kiln` skill, `.claude/kiln` link to the plugin, machine settings through `kiln set`.
