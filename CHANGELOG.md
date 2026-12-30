# What's new in kiln

One entry per release, the most recent first: `## vX.Y.Z — date`, then one line per visible
change (`- …`), breaking changes first (`**Breaking**`). `kiln update` shows the entries of the
releases a project crosses; `kiln version cut` drafts the entry of the release it cuts, on the
`release/vX.Y.Z` branch, rewritten before its first candidate. Names are those of their release:
entries before v0.4.0 quote kiln's former French names.

## Unreleased
- Fifteen skills of the `repo` plugin run only when you type them (`/repo:tidy`, `/repo:split`, `/repo:color`…): their descriptions no longer weigh on every session.
- Nuxt: `experimentalMinChunkSize` leaves `nuxt.config.ts`: Vite 8 refuses this Rollup option, which only made `nuxt typecheck` fail.
- `ion repo dev` finds more of what a repo runs (workspaces, poe tasks, Laravel, .NET Aspire) and never starts a server twice.
- Docs: short guides in `docs/`, from the first score to the updates, a page per theme of the Ion standard, and ion-repo compared with its neighbours.
- `ion repo set --global telemetry=on|off`: opt-in command counts, off by default. Nothing is asked nor sent yet: [Telemetry](docs/telemetry.md).
- ion-repo is now under `MIT OR Apache-2.0`, your choice; what it writes in your repo is yours, under MIT-0: no notice to keep.
- **Breaking**: `ion repo new` in a terminal asks about your situation, not about tools: what it is for, who uses it, who works on it, what happens if it breaks (the size follows), private or open source; then a recap where a number changes its line. `--tailored` asks everything and replaces `--all-questions`, still read with a warning. Outside a terminal, with `--defaults`, or with the type, the size and the language given, nothing changes.
- `ion repo set profile`: say once per machine what you know well, a little, or want to learn; the advised stack fits it, and Claude Code reads it in every session.
- `ion repo new` in a repo that already holds code offers `ion repo adopt`.
- `ion repo ci` replays the `sbom` workflow too; as on GitHub it is informative: red, it is written so in the verdict, which stays green.
- **Breaking**: the release channels change names: `beta` is now the release candidates, open to anyone (the former `internal`), and ion-repo's own development, read live from its checkout, is `edge` (the former `beta`). A machine keeps what it follows: its setting is read under the new name at once, and rewritten by `ion repo update`.
- `ion repo status --releases` shows what each repo has to release: commits ahead of `main`, last release tag, license, `pypi_name`, deployment and what blocks a release.
- `ion repo update --all --prepare` prepares every repo on its branch, reports each one, and merges only the clean ones after a yes; the next run takes up what was left, conflicts settled or checks fixed by hand.
- `ion repo status` is faster: copier is no longer imported, and the repos and the latest release are read at the same time.
- A compaction no longer loses the session's place: branch, ticket, uncommitted files, open tasks, last request and last words are handed back to Claude right after it.
- Near the end of the 5-hour usage window (90 %, or sooner at a fast pace), Claude is told to finish its step, commit and pause the session (needs ion-repo's status line).
- Claude can no longer call a task done with findings it just added: when it stops, the charter's bans and ratchets are checked on the files the session edited, and only what was added comes back to it, once. `ion repo set stop_check=all|bans|off`.
- `ion repo new` and `ion repo publish` push `main` alone before `develop`, and say so when GitHub did not register the CI workflow of the new repo.
- `/repo:release` checks that every name `.env.example` declares is set on the host (Worker secrets and variables, or the server's `backend/.env`), by names only: a missing one stops the release with the command that sets it, one marked `optional` only warns.
- Django: `ion repo set booking=true` adds a `booking` app (with `podman=true`): two overlapping slots of one resource are refused by PostgreSQL with a `409`, also when asked at the same time.
- Django: a missing or rejected Turnstile token is now a `400` (`CAPTCHA_REQUIRED`, `CAPTCHA_FAILED`), not a `500`; a connection Cloudflare drops, or its own `internal-error`, no longer blocks the form. A fresh Django project passes `ruff` and mypy again.
- CI: the coverage and reports of a project in a nested folder (`app/api`) are uploaded: the reusable `python`, `django`, `maven` and `pnpm` workflows replace the `/` an artifact name may not hold.
- The branch guard refuses bulk staging (`git add -A`, `git add --all`, `git add .`, `git commit -a`, `git commit --all`) and asks Claude to name the files.
- `ion repo check` without `--tests` now ends on "All checks pass (tests not run: --tests).", not as if the tests had passed.
- `ion repo check` that writes a missing `backend/.env` without starting its database now says how to start it.
- `ion repo check` types what the mypy config names (`files`, `packages`, `modules`) instead of the whole folder, which could stop on files kept out of mypy.
- `/repo:release` proves the deployment started: a Cloudflare Worker that built nothing within a minute of the push, or a server still running an older image, is reported instead of waited on.
- The end-of-work report is drawn in color in Claude Code (a banner for the result, a pill for each part's title), its parts marked `·`, `!`, `›`, `×` instead of `◆`.
- The end-of-work report reads faster: it opens with the result, Done appears only when it adds to it, Critical keeps what would change your answer, and `detail` gives the rest.
- The answer of an Ion tool's skill is no longer framed by two double lines; `ion repo frame` still prints them on demand.
- The end-of-work report (`debrief` output style) is shorter: each fact said once, Done keeps what teaches something, and To do is a single next step instead of three.
- Git hooks run with prek (a Rust rewrite of pre-commit that reads the same `.pre-commit-config.yaml`, much faster to start) when it is installed: `ion repo install` installs it as a uv tool and puts its hook in place, `ion repo update --major` autoupdates through it, and `ion repo doctor` accepts either prek or pre-commit. Where prek cannot be installed, pre-commit stays the fallback.

## v0.4.17 — 2026-12-10
- **Breaking**: the backlog is a folder, `docs/backlog/`, with one file per ticket and per release; `docs/backlog/backlog.md` is gone. `ion repo update` splits the old file, and names each ticket file after its title.
- **Breaking**: tickets and releases have a format agents can work from: `Session` (model and effort), `Touches`, `Release`, `Files`, `Done when`. `ion repo update` converts what exists.
- New stack: a Tauri desktop app, Rust core and React front, with its CI and an optional Linux program for WSL (`linux_sidecar_bin`); `desktop_macos=false` builds for Windows alone.
- Django, mail: a `mailing` app (migration `0001`) with a fallback relay once the main one's daily quota is spent, unsubscribe headers, refused addresses remembered, typed HTML sanitised, and calendar events (`.ics`) attached, updated and cancelled.
- Django, personal data: a `privacy` app exports and erases what is stored about a person; `manage.py check` fails on a personal-looking field with no export nor erasure. `erase_inactive_users` erases accounts not seen for a chosen time; nothing is erased by default.
- Django, work outside requests: the answer `worker` (`ion repo set worker=none|celery`) is `none` below a large project. It ships a `jobs` app (migration `0001`): an outbox, scheduled jobs kept in the database, day-before reminders, and a `scheduler` container with its health probe. A medium project already on Celery sets `worker=celery`.
- Django, also: `local_to_utc` for typed local times, safe at both clock changes; error reporting off by default and sending nothing personal.
- New: a fleet, one repo for many Astro sites, each one checked; a site can stay on an older core or leave the fleet, and `ion repo preview --site <slug>` uploads a preview of one site, never to production.
- New: a repo can be its own Claude Code plugin, with or without code.
- VPS: a project can run extra services, and the server backup copies the project's buckets off-site.
- Generated tests are strict and run in random order; the Django test database is built without migrations, `charter migrations` lints them (squawk), and Nuxt fronts get Vitest.
- `ion repo ci` also replays the `infra.yml` jobs, runs always-run steps after a failure, and never replays a `sudo` preparation.
- Generated Dependabot opens security updates only; upgrades come through `ion repo update`.
- `ion repo update` starts a ratchet it adds at the debt the repo already has, runs in a worktree on a protected branch, and no longer turns the old sample ticket into a real one.
- Fixes: front images build on Node 25 and later; gunicorn starts in a read-only container without errors; slugs keep œ, æ and ß; route method exports are no longer homonyms; file names with spaces are listed.
- `docs/versions.md` lists the stack's versions, and the charter fails when containers, CI or tool files drift from it.
- Constants: the [CONSTANTS] naming rule and its counters in the charter.
- CI: a `breaking` job refuses an API route broken against `main`'s schema (oasdiff).
- `ion repo session` prints the line that opens a Claude Code session on a ticket, with its name, model and effort; `--subagent` prints a subagent's brief, `--agy` the Antigravity line.
- `ion repo clones` shows the duplicated code a branch brings; `/repo:merge` judges it.
- `ion repo ci` is faster: front checks side by side within one budget of cores, tool caches kept between runs (`--cold` ignores them). It also replays the end-to-end job when its only services are PostgreSQL and Redis.
- `ion repo check --tests` runs only the tests a branch's change reaches, on a throwaway PostgreSQL and Redis of its own. A full run feeds the repo's test ledger, and a flaky test's quarantine expires after 14 days at most.
- npm fronts: an adopted repo locked by npm keeps npm in its rules, CI, updates and audits.
- `ion repo set` takes `protected_branches` (guarded in place of `develop`), `backend_dir` and `frontend_dir`.
- `ion repo publish` on a repo already on GitHub makes `develop` the default branch (created if missing), protects it and `main`, and turns on Dependabot's security fixes.
- Claude Code: the `debrief` output style is no longer forced, the Playwright MCP server is a plugin of its own, off by default, and the status line uses less CPU.
- `docs/backlog/done.md` keeps the current month; earlier ones move to `docs/backlog/done/`.
- New worktrees start with warm mypy and ruff caches; ESLint keeps its cache, at commit too.
- Security: Nuxt 4.7.0, Next.js 16.4.6 and ESLint 10.16.0 fix published advisories in generated fronts.
- Fixes: `ion repo update` leaves deleted the project-owned files you deleted, and no longer stops on an outdated pnpm lockfile; end-to-end tests never run against the production build; `ion repo dev` keeps an Astro server attached under a coding agent; a repo without `charter.toml` skips the charter; plugin scripts run on Python 3.11 again; `.env.example.jinja` and the archive's index can be edited.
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
