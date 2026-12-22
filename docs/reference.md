# ion-repo reference

> **kiln is now ion-repo** (31 October 2026), the repo tool of the Ion family: the command is `ion-repo`, typed `ion repo …`; the uv tool `ion-repo`, installed from GitHub (on neither PyPI nor Homebrew); the Claude Code plugin `repo` (skills `/repo:merge`…) in the `ion-repo` catalogue. The `kiln` command is gone since v0.4.13; the last `kiln-cli` (v0.4.11) moves a late tester to `ion-repo` at its first run. `ion repo update` moves a project's old names: rules in `.claude/rules/ion-repo/`, skills `/repo:…`, `[REPORT-TO-ION-REPO]`, variables `ION_REPO_…` (`KILN_…` still read), plugins `repo@ion-repo`, waivers in `waivers.toml` (`git mv` of `kiln-waivers.toml`, still read while alone; both present is an error of `charter`); `ion repo install --machine` moves the machine's kiln catalogue to `ion-repo`.

Everything ion-repo offers, at the release it is: every command and option, every setting, the
reusable workflows, the Claude Code plugins, the charter engine and how ion-repo ships releases.
The [README](../README.md) shows what ion-repo is for, the [guides](README.md) take one subject
each, starting with [Getting started](getting-started.md); this page is what you look things up in.
`tests/test_docs.py` fails when a command, option, setting, plugin, skill, hook or workflow is
missing here.

- [Installation](#installation)
- [Commands](#commands)
- [Size](#size)
- [Recommended stack](#recommended-stack)
- [Settings](#settings)
- [What a generated repo holds](#what-a-generated-repo-holds)
- [Self-hosted VPS deployment](#self-hosted-vps-deployment)
- [Frontend on Vercel](#frontend-on-vercel)
- [Dependency updates](#dependency-updates)
- [Fleet of sites](#fleet-of-sites)
- [Reusable GitHub workflows](#reusable-github-workflows)
- [Local CI replay](#local-ci-replay)
- [Claude Code plugins](#claude-code-plugins)
- [Pieces of other Ion tools](#pieces-of-other-ion-tools)
- [Evolving the template](#evolving-the-template)
- [Charter engine](#charter-engine)
- [Releases](#releases)

## Installation

Prerequisites: [uv](https://docs.astral.sh/uv/) and git; [pnpm](https://pnpm.io/) (Node 24) for a
JavaScript frontend; a JDK 25 and `unzip` for a Java backend; [podman](https://podman.io/) for
containers; [gh](https://cli.github.com) for the GitHub repository, which `ion repo new` creates by
default (if `gh` is not logged in, ion-repo starts the login and prints
https://github.com/login/device).

```sh
uv tool install ion-sh && ion add repo
```

Installs `ion`, then two commands, `ion-repo` and `charter` (`charte`, its name before 0.4.0, is
still accepted), at the latest release, installed from GitHub (ion-repo is on neither PyPI nor
Homebrew). To follow candidates (`beta` channel) or a specific commit:
`uv tool install git+https://github.com/antoine-tena/ion-repo@<tag>`. macOS, Linux, and Windows
through WSL. When a release is out, the session-start hook offers to update the tool, then each
repo; by hand: `ion upgrade repo`, then `ion repo update` in the repo.
Bash completion: `eval "$(ion-repo completion bash)"` in `~/.bashrc`.
Python 3.14 is required; uv downloads it if needed. On the first `ion repo install`, ion-repo asks
for the machine's system (Linux, WSL or macOS) and stores it in `~/.config/ion-repo/config.toml`
(moved from `~/.config/kiln/` on first read), with default `owner` and `team` if added there.

## Commands

<p align="center">
  <img src="assets/ion-repo-home.svg" alt="ion-repo's welcome screen: a pixel-art ion-repo above its commands, grouped by project, day to day, the Ion standard and all repos" width="620">
</p>
<p align="center"><i><code>ion-repo</code> on its own: every command, grouped by what you are doing.</i></p>

`set` and `update` work on a branch, from a clean tree; a conflict between the template and a
local change is marked in the file (`<<<<<<<`). Read it over, commit and merge into `develop`
(skill `repo:merge`, no pull request nor approval to wait for).

`new`, `install`, `update` and `status` open on a banner: a pixel-art ion, ion-repo's version,
the command, the project (size, stack) and its folder. Outside a terminal, a single line of text
takes its place. Each external command (`uv sync`, `pnpm install`, checks…) runs behind a spinner
showing the time elapsed and its last line, then leaves `✓ command  duration`; its full output
shows only when it fails. A framed summary closes the command: verdict, total duration and that of
each step. `ION_REPO_VERBOSE=1 ion-repo …` gives the commands' full output back.

Without a folder, `ion repo new` asks for the project's name and creates it in the current one.
What no option nor answer sets takes its recommended value.

`ion-repo` alone (or `ion-repo --help`) opens the home screen: the commands by section, and
examples. `ion-repo <command> --help` (or `-h`) draws a command's options the same way: the banner, a short usage line (`ion repo new [options] [directory]`), its arguments and options. `ion-repo --version` (or `-V`, `-v`) prints the version. `--plain` or `NO_COLOR` disables colour, spinners, box drawing and symbols everywhere, matching the output outside a terminal.

| Command | What it does |
|---|---|
| `ion repo new [dir]` | Questionnaire, generation, the other Ion tools' pieces its answers bring ([Pieces of other Ion tools](#pieces-of-other-ion-tools)), lockfiles, install, first commit on `main`, then `develop` where all work happens. In a terminal, a few questions about the situation, never about tools, then a recap to correct ([What `ion repo new` asks](#what-ion-repo-new-asks)), then each brought piece's own questions; the rest by option: `--name`, `--title`, `--description`, `--type`, `--size`, `--backend`, `--frontend`, `--language`, `--owner`, `--team`, `--podman`, `--vps`, `--goal`, `--prod-url`; `--no-github` (local only), `--no-install`, `--template` (another source), `--tailored` (every question, the former `--all-questions`), `--defaults` (defaults for every unanswered question, pieces included), `--data <tool>.<question>=…` (answer without asking). `--fleet` makes one repo for many Astro sites ([Fleet of sites](#fleet-of-sites)). `--agents codex,cursor` (or `none`) says which coding agents to lay the instructions for, otherwise the machine's answer (see `agents` in [Settings](#settings)). |
| `ion repo adopt` | Bring an existing repo that ion-repo did not generate to the level of `ion repo new` (`--template` for another source), on a work branch (`chore/ion-repo-adopt`, opened by ion-repo when run on `main`, `master` or `develop`): the template rendered with what ion-repo finds in the repo (the stack, from the marker files of `backend/` and `frontend/`, or of the root when the code lives there: a Vite app or a `manage.py` at the root, recorded as `frontend_dir = "."` or `backend_dir = "."` in the answers, which CI, hooks, rules, charter, Dependabot, `ion repo check` and `ion repo dev` follow; the size via `--size`; the owner, from the `origin` remote) and every file the repo lacks laid: `CLAUDE.md`, `.claude/rules/ion-repo/`, the size's `charter.toml`, pre-commit hooks, the CI calling ion-repo's workflows, `docs/backlog/`. Never overwrites a file: those the repo has, and its code folders, are recorded under `kept` in `.copier-answers.yml`, which `ion repo update` never writes either; the `.gitignore` gets the template's missing lines. Then the existing debt the charter finds. From then on `ion repo update` replays the template like in a generated repo; a repo adopted before 0.4.6 is completed by `ion repo adopt` again. The instructions are laid for the machine's agents and those the repo already has files for (`AGENTS.md`, `.cursor/`, `GEMINI.md`…), or for `--agents`; an `AGENTS.md` already there is kept, `CLAUDE.md` importing it. |
| `ion repo publish` | Create the private GitHub repo and protect its branches, for a project generated without `gh`. `main` is pushed first and alone, then `develop`; when GitHub still does not list the generated `ci.yml` afterwards, it is said, with how to get it registered (change the file on `develop`, commit, push). On a repo already on GitHub (an adopted one), make `develop` from `main` where it is missing, make it the default branch, add the `main` and `develop` rulesets it lacks (and bring one that is not enforced, or whose bypass does not match `production`, back to what it should be) and turn on Dependabot's security fixes. |
| `ion repo install` | Set up a machine after a clone: tools (prek, or pre-commit with pre-commit-uv where prek cannot be installed; podman-compose), dependencies (`cargo fetch` for a Tauri app, which names WebKitGTK's packages on Linux and WSL when they are missing), `.env`, migrations, git hooks. Outside a repo, or with `--machine`, ion-repo for the whole machine: the `ion-repo` command as a uv tool, the plugin catalogue and the `ion-repo` plugin at user scope (every Claude session), the machine's settings. Re-runnable: only what is missing is done. Asks once which coding agents you use (Claude Code, Codex, Cursor, Gemini CLI, Copilot, several, none); without Claude Code, its plugins and status line are left out. |
| `ion repo dev` | Run the project on the machine, in the background. The code you edit runs there, reloaded at each change: the stack's servers and the processes a folder's `Procfile.dev` lists (`worker: uv run celery -A core worker`, in foreman's format). A folder the stack does not serve, such as an adopted repo with Vite and Express at its root, runs the `dev`, `dev:*`, `server`, `serve` and `watch` scripts of its `package.json` (`start` when there is none of them), with the package manager its lock names (a workspace member without a lock takes the root's), its dependencies installed first when `node_modules/` is missing or older than the lock. No server is started twice: a `dev:*` or `watch` script that only varies `dev`, or that `dev` or a `Procfile.dev` line already runs, is left out, as is a root script that only runs a folder with its own server (`bun run --filter frontend dev`). A folder with neither is recognised from what it holds (after Railpack and Nixpacks): the `dev`, `run`, `serve`, `start` or `watch` target of its Justfile or Makefile (or such a poe task of `pyproject.toml` that starts a server; a Django or FastAPI backend runs it instead of the stack's command only when it serves the application: uvicorn, gunicorn…), the server its devcontainer starts (never a command preparing the container), a Heroku `Procfile` (`release:` aside, only where nothing else runs the folder, a `Procfile.dev` included), then its framework (.NET Aspire, Django, FastAPI, Flask, Streamlit, Deno, Express or Hono, Go, Rust, Rails, Laravel, Spring Boot, Quarkus, Phoenix, static HTML; a Go or Rust program only with a web library). A Laravel app runs its PHP server beside its asset scripts (`composer run dev` when it has that script). What this finds on public repos: [dev-detection.md](dev-detection.md). The folders of a monorepo are looked at too (npm and pnpm workspaces, `apps/*`, `services/*`, `packages/*`, `api/`, `server/`, `web/`, `client/`, `app/`, `worker/`), unless the root runs them itself (its own `dev` script, `Procfile` or target). A repo with nothing but a compose file running its own services gets those. The stack's front goes through its lock's manager too: an adopted Nuxt app kept on npm runs `npm run dev`, not `pnpm dev`. What you never edit runs in podman or Docker (podman first): the `db`, `postgres` and `redis` services of the compose file, restarted with their data and waited for (health check) when a process outside the front needs them. A server whose port another process already holds (another project's `ion repo dev`) runs on the next free one, and in a linked worktree each server that can be told its port starts from its usual one plus an offset of 10 to 999 drawn from the worktree's name (the same worktree always asks for the same ports), told by its command or its environment (`runserver 8001`, `--port`, `NUXT_PORT`), and named with its real URL; `--port PORT` or `--port SERVICE=PORT` chooses a port explicitly; Django's `runserver` runs with `DATABASE_CONN_MAX_AGE=0` so its per-request threads do not fill PostgreSQL; the other processes follow it: a value of their environment naming the old port names the new one, and the front gets the backend's real address (`NUXT_BACKEND_URL`, `BACKEND_URL`, `API_URL`, and a variable its config reads with a default on the old port, such as `NUXT_PUBLIC_API_BASE`). A server is taken as ready once its own process listens on its port, never another one answering there. A server that cannot be told its port (a `Procfile.dev` line) is not started: ion-repo names the process holding it, or the worktree whose `ion repo dev` holds it. A small project runs everything at once; from three processes on, ion-repo asks what to run (everything, as last time, the front alone, or one by one; the front alone reads its folder's `.env` and not its `.env.dev`, the full local stack's overrides, so it can run on a remote API), and `--only django,nuxt` answers without asking. Once each server answers, ion-repo shows where to open it and offers to follow the logs (Ctrl+C leaves them, the servers keep running). Then `ion repo dev status` (`--all` shows port, worktree, RAM and age across every worktree of this repo), `ion repo dev logs [service]` (`-f`, `--follow`, to keep reading) and `ion repo dev stop` (`--others` stops only the other worktrees), databases included unless another worktree of the repo still runs on them; `ion repo dev` again shows what runs. `--foreground` keeps it in the terminal, output interleaved and prefixed by process in colour (`django │ …`), until Ctrl+C. `--containers` runs the whole stack in podman instead, as in production. In a repo ion-repo's stack does not serve, whose compose file runs the project's own services while ion-repo would run its `package.json` scripts, the terminal offers the compose services in podman or the scripts on the machine, the last answer kept as the default; outside a terminal the scripts run and the compose file is pointed to. Outside a terminal (a script, a Claude session), nothing is asked. |
| `ion repo check` | Ruff and mypy for each Python project, ESLint and type checks for the front, rustfmt and Clippy for a Tauri app's Rust core, then `charter`; the test suites (pytest, including Schemathesis API fuzzing, Hypothesis + CrossHair property tests and syrupy snapshots, Nuxt Vitest and Playwright `test:e2e` (it downloads its Chromium the first time; `PORT=3010` when another project holds 3000), Astro/Vite/Tauri `test`, Maven tests, `cargo test`) only with `--tests`, the release runs them all (`ion repo ci`), and without it a green run ends on "All checks pass (tests not run: --tests).". Only what the branch changed, unless `--all` or on a `release/` or `hotfix/` branch, which starts level with the integration branch. With `--tests`, pytest runs only the tests that change reaches, one line telling which and why: the tests of each Python package (the top-level folder, under `src/` in a src layout) holding a changed file, a changed test file by itself, and the packages whose test files import a changed module directly (the imports are read, not followed); a changed `conftest.py`, `pytest.ini`, `pyproject.toml`, lockfile or Python file at the root of the project, the settings, or a shared `core/`, `common/` or `shared/` package runs the whole suite, as `--all` does, and none is run when only files outside any tested package changed. The suites of the front, Maven and `cargo test` are not narrowed. A Nuxt, Next or Astro front with no backend (not a fleet) is also built with `--tests` when its `package.json` has `test:smoke`, then that smoke test runs (`node --test test/smoke.test.mjs`, no dependency): the home page of the built site carries the site title (Nuxt: its server is started on a free port); `ci.yml` runs it after `build`, and the file is the project's once written. The databases of the compose file are no longer started when `ci.yml` has a Django job: each run uses its own throwaway PostgreSQL and Redis, so two worktrees checking at once never share a database. mypy checks what its config names (`files`, `packages` or `modules`), the folder when it names nothing. Typing goes through `charter types` when the charter declares `[types]`; a Django backend's tests run on the throwaway PostgreSQL and Redis of the Django job of `ci.yml`, with its variables, as `ion repo ci` replays them. A missing `backend/.env` is written from `.env.example`; when this run does not start the compose file's databases, a line says how to. Missing or outdated `node_modules` are installed from the lockfile first, a venv moved with its repo reinstalled. A front's scripts run through the package manager that wrote its lock (`npm run lint` in an adopted npm repo, which pnpm would install over); a check the repo has no means for (a `lint` or `typecheck` script its `package.json` lacks, mypy neither its venv nor its `pyproject.toml` has) is named and skipped, not failed. Each check prints its time and a total. With `--all` (or on a `release/` branch), a note names a missing GitHub ruleset, as `ion repo doctor` does, without failing the run. A full run with `--tests` (`--all`, or a `release/` branch) appends to the repo's test ledger, if the repo has `docs/exploitation/test-ledger.md`, the duration of each check, the 30 slowest tests (pytest `--durations`) and the tests that failed then passed on retry. A test marked `@pytest.mark.quarantine(until="YYYY-MM-DD")` is a known flaky one: the check fails once that date is past, or when it is more than 14 days away, so a quarantine never becomes permanent. In a fleet, the sites the branch changed are each checked ([Fleet of sites](#fleet-of-sites)); `--site <slug>` checks one alone, `--site <slug> --json` printing its report and nothing else. |
| `ion repo test` | The test suites alone (pytest, Vitest or the front's `test` script, Maven, `cargo test`), no lint. `--changed`, the run for the loop after each edit and the default the generated rules give Claude, narrows it to what the edits touch, on what the branch changed since the integration branch, untracked files included. Python: pytest-testmon, added for the run (`uv run --with`, nothing to install nor ignore), reruns only the tests whose executed code changed since its last run, the first run being the whole suite; its data lives in the worktree's git folder, a new worktree starting from the main tree's, and coverage is off for a subset. It follows Python code and installed packages: after a data or configuration file changed, run the full suite. Where testmon cannot be loaded (offline), the tests of the changed packages, as `ion repo check --tests` picks them. Front with Vitest: `vitest related` on the changed files, the whole suite when `package.json`, the lockfile, a Vite, Vitest, Nuxt or TypeScript config changed or a file was deleted. Maven and Cargo are not narrowed. A Django backend's tests get the databases of its CI job, as in `ion repo check`. The full suites stay in `ion repo check --all --tests` and the CI. |
| `ion repo preview --site <slug>` | In a fleet repo (or one of its worktrees): builds the site as `pnpm build <slug>` does, then uploads it as a preview version of its Worker, never to production ([Fleet of sites](#fleet-of-sites)); `--json` prints `{"slug": …, "address": …}` alone. |
| `ion repo clones [--base REF \| --all]` | The duplicated code the branch brought, one line each: the copy, then the original to reuse (`file:lines ← file:lines`), `(renamed)` when only its names changed, `(similar)` for a function of a like structure written apart (jscpd `--similarity`, functions of fewer than 80 syntax nodes left out: those already reduced to one shared call match by their shape alone). jscpd (MIT, Rust engine, run by `uvx`, pinned) scans the whole repo in a few seconds without Claude and compares it with the commit where the branch left the integration branch (`--base`: another ref), so only new clones show. Lockfiles, `migrations/` and JSON files are left out; a repo's `.jscpd.json` adds its own `ignore` patterns. A report, never a failure: `/repo:merge` runs it after the linters and Claude judges each clone (reuse the original, adapt it, or keep the copy). `--all` lists every duplicate of the repo instead, for `/repo:dedupe`. |
| `ion repo set [key=value…]` | Show or change the repo's settings (see [Settings](#settings)); the repo is re-rendered (`<tool>.<question>=<value>` writes the answer into `.copier-answers.<tool>.yml`, validated by the piece's own `validator`, and reruns that piece's update). Outside a repo, or with `--global`, this machine's settings (`system`, `owner`, `team`, `code_dir`, `channel`, `statusline`, `statusline_palette` = the status line's colors: `ion` (the logo's, the default), `stone-fire` (the default before), one hue each from the least to the most striking (on a dark terminal, dim to brightest) `red`, `orange`, `yellow`, `green`, `teal`, `blue`, `violet`, `pink` (`rose` of before 0.4.14 read as `pink`), `solarized`, `nord`, `dracula`, `gruvbox`, `catppuccin`, `tokyo-night`, `forest`, `mono`, `one-dark`, `monokai`, `everforest`, `kanagawa`, `rose-pine`, `github-dark`, `ayu`, `material`, `slate`, `zenburn` (`stone-fire` by default), offered at the first `ion repo install` by their colors (all well, to watch, to handle, urgent; `--levels` of the script, `--preview` draws a style for a sample session, `--help` lists its options), each dark or light after Claude Code's theme (`/theme`), with color-blind safe levels (blue, orange, vermilion) under its `-daltonized` themes, `ai_trailers` = whether Claude's commits and pull requests say Claude helped: `disclose`, the default and the answer to "choose for me" at the first `ion repo install`, or `never`, which empties Claude Code's `attribution` and makes the branch guard refuse a `Co-Authored-By: Claude`; `agents` = the coding agents you use, several with commas or `none`, whose instructions new and adopted repos get; `telemetry` = opt-in anonymous command counts, `on` or `off` (the default; nothing is asked nor sent yet: [Telemetry](telemetry.md)); `frozen_repos` = the repos of the code folder, by their path in it, that `ion repo update --all` leaves as they are, such as a witness repo kept at an old release on purpose; `update_reminders`, also written `update-reminders` = how often session start may ask to update the tool or a repo: `each`, at every session where the refusal pace allows it, `daily`, or `weekly`, the default; a repo is not asked about releases that leave the template as it is and announce nothing breaking nor to do after updating, the next `ion repo update` brings them in; when an update crosses several releases, it shows their breaking changes first, then one short note each; `reference_repo` = path to the reference repo measured read-only and on a local copy after `ion repo fix` at `ion repo version cut`; `language` = the language `ion repo new` proposes, `developer` = `yes` or `no`, `profile` = what you know, `python:well,vue:learn`, asked by `ion repo set profile`, [Your profile](#your-profile)); a key that only the machine has (`statusline`, `statusline_palette`, `channel`, `system`, `code_dir`, `ai_trailers`, `telemetry`, `update_reminders`, `frozen_repos`, `reference_repo`, `developer`, `profile`) goes there from a repo too; kept in `~/.config/ion-repo/config.toml`, moved there from `~/.config/kiln/` at the first read. |
| `ion repo waive [RULE\|file]` | Waive an ion-repo rule (`--paths`, `--reason`), or freeze a generated file so `ion repo update` leaves it alone; `--renew` moves to the next tier (a week, a month, three months, six months) and keeps the waived paths unless `--paths` picks the entry; `--permanent` for a waiver with no deadline, `--upstream` to link the issue or PR opened on ion-repo. No argument: list the waivers. |
| `ion repo update` | Move to the latest ion-repo release (with a box listing what's new in each release crossed), compatible dependency upgrades, then checks. `--major`, `--no-template`, `--no-deps`. On the front, `typescript` stays on 6 (typescript-eslint and vue-tsc cannot run TypeScript 7) and `@types/node` on the major of `.nvmrc`, `--major` included. Run on `main`, `master` or `develop` with a clean tree, it opens its work branch itself (`chore/ion-repo-update`, dated when that one exists). `--rehearse` plays it on a throwaway clone first and only reports, the repo untouched. After the template, each piece of another Ion tool its answers bring is laid or updated (three-way, conflicts inline; a piece out of reach gets a note, its files untouched). After the template (and on every run, `--no-template` included), `ion repo fix`'s converters close what it leaves to the repo (actions and ion-repo's workflows pinned by SHA, digests), uncommitted like the rest; ion-repo's workflows pinned by SHA follow the next release without a conflict, then are pinned again. In an adopted repo (`ion repo adopt`), only what belongs to ion-repo moves: its names of 0.3 first (`charte.toml` → `charter.toml` with the repo's rule identifiers kept, the `charte` command of its hooks, the workflows `charte.yml`, `contrat-api.yml`, `securite.yml` and their inputs; the files whose own text still cites them are listed; a `docs/a-faire/` becomes ion-repo's `docs/backlog/`, `AF-NN` tickets turned `T-NN` with the same numbers), then the references to ion-repo's workflows, to the latest public release (ion-repo's `develop` on the `edge` channel), their inputs checked. Only a release of ion-repo updates a repo: a tool built from a checkout is refused, with the command that installs the release. A conflict the template leaves (marked `<<<<<<< before updating`) stops it right after the template, named, before the dependencies: resolve it, commit, then `ion repo update --no-template`, which runs the converters and the dependencies. It shows the score before and after, with the rules added to the grid since the repo's version that apply to it. It stops before the checks, committing nothing, when rules the repo already met are lost and the score on them drops; a drop that only comes from new rules passes. Not compared when the template leaves conflicts. |
| `ion repo tickets [PATH…]` | Write the repo's ticket IDs as `<repo>#T-NN` in `docs/backlog/` and `CLAUDE.md` (plus `PATH`s): shows the plan and what it leaves alone, writes on a yes, a second run changes nothing. `--dry-run`, `--yes`. `ion repo update` offers it. |
| `ion repo update --all` | Update every ion-repo repo in your code folder, one worktree each, merged only if checks pass (the checks run once the update is whole: a repo with nothing to take gets no branch, a template conflict is reported as such, to resolve in its worktree; a repo of `frozen_repos` is left as it is): one line per repo (✓ or ✗, the outcome, the duration), each repo's full output in a log under `~/.cache/ion-repo/update-all/`, named for a repo left to finish by hand; `--verbose` shows it all as it runs. `--all --prepare`: prepare every repo on its branch first, report each one (conflicts left, checks), then merge only the clean ones after a yes (`--yes` skips asking). What is left unmerged is taken up by the next `--prepare` run, nothing prepared twice: once the conflicts are settled in the worktree it was reported in (no need to commit), what they held back runs (conversions, dependencies), then the checks; after a fix of failed checks, or a no, the integration branch is merged in and the checks run again. A worktree left by a run that broke halfway is left as it is. `--all --rehearse`: each update on a clone, nothing touched, a summary per repo. |
| `ion repo status` | Branch, clean tree, template release (`v0.4.0 → v0.4.2` when behind), waivers, stack — for every ion-repo repo, then the most waived rules across them. `--releases` shows instead, per repo: commits of the integration branch ahead of `main` (local and origin's refs, nothing fetched; `0` when `main` already has the same files), last release tag, license, `pypi_name`, deployment and release blockers (`production=false`, no `main`, dirty tree, expired waiver, PyPI without license or `pypi.yml`). |
| `ion repo version` | In ion-repo's own repo: latest public release, candidates (age, adopting repos, ready to promote), the number the next release should take and the planned tickets still open. When the next planned release is a milestone (`vX.Y.0`), it is named instead of a patch; `--minor` cuts it. `--stable` leaves 0.x for 1.0.0, says that strict semver applies from then on, and refuses without a `## v1.0.0` note in `CHANGELOG.md` on `develop` stating what is public API (the grid format included) and how long a major is supported; `cut --stable` puts that note at the top of the entry. `ion repo version cut` cuts the release branch with a drafted changelog entry (when `reference_repo` is set in machine settings, it runs `ion repo score --json` read-only on it and on a local copy after `ion repo fix`, adding a `Reference repo:` line to the entry; a score drop stops the candidate until explained with `<!-- reference-drop: why -->`; ending with a quality sheet: scored rules, rules with a detector, time to score ion-repo itself; precision, recall and crashes marked not measured until a labelled corpus exists), then (once the entry is rewritten) checks that `antoine-tena/ion-repo-rehearsal` can be cloned anonymously, runs the checks, waits for GitHub's CI and tags `-rc.N` only on green; `ion repo version promote` tags the ready candidate (green CI; `--urgent` skips the soak and the adopting repo), merges it into `main` and `develop`, and PyPI and the GitHub Release follow. |
| `ion repo standard [RULE-ID]` | The Ion standard, held by ion-score, the Ion family's rules engine, which ion-repo depends on (alias: `ion repo grid`; the same commands as `ion score grid`, `ion score grade` and `ion score fix`): the practices ion-repo holds as the best today, one small TOML file per rule, each with its why, its sources (checked and dated), its level (adopt, trial, assess, hold) and how it is detected and fixed. `--theme`, `--scope`, `--level` filter; a rule ID shows it in full, with how to waive it. |
<<<<<<< HEAD
| `ion repo score [PATH]` | Any repo, made by ion-repo or not, measured against the Ion standard's scored rules in about a second, without a token: a score out of 100 and one per pillar (every rule that applies weighs the same; rules outside the repo's stacks, or with nothing to look at, are left out), the three gaps to close first, then each gap with its reason, where it is, its source and what closes it, and the score again at the end so that a long list does not scroll it out of sight. At a terminal the report opens on the banner, the Ion logo above the score; piped, with `NO_COLOR` or `--plain`, it is words alone. Waived rules (`waivers.toml`) are shown apart. What the files cannot say, the GitHub settings (the default branch neither force-pushed nor deleted, plus a linear history when the repo does not merge with merge commits; secret scanning and push protection; Dependabot alerts and security updates; private vulnerability reporting on a public repo), is read through `gh` when it is logged in with admin rights on the repo, each gap with the direct link to its settings page; ion-repo never reads, stores nor prints the token. Without that access these rules are left out and the score says the settings are unknown, never a failure. A read is kept a day (`~/.cache/ion-score/forge/`) and skipped in CI, so a setting's detail stays on the owner's machine: the badge, a report to ion-repo and a CI log carry the score and the rule IDs alone. Files are read as they are: a source that is not UTF-8 is decoded (its byte order mark, then cp1252 or latin-1) and listed rather than read as empty, a binary file (a NUL byte in its first 8 KB) and a minified source (a line over 1,000 characters) are left out of the code rules. Coding without an agent is no fault: a rule about agent files (`AI-CONTEXT`) is out of the score, shown as advice only to a repo worked with one (a `.claude/`, `.cursor/`, `.codex/` or `.gemini/` folder), and a map of the repo counts wherever it is written (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md` as well as `CLAUDE.md` or `AGENTS.md`). Stacks the Ion standard does not cover yet (Java, .NET, PHP, Go…), known by a manifest or by their sources alone, are named; when none it covers is found, the score says it rests on the universal rules only. So are known packages no rule covers yet (Celery, SQLAlchemy, React…) and the rules waived again and again. In a terminal, ion-repo then offers to tell ion-repo, showing the exact lines that would leave and nothing else (never code, a path or a private package name): one issue per gap on GitHub, a 👍 when it is already open, a prefilled link without `gh`; "never" holds for the repo, and a line told once is not offered again. `--all` lists every rule and location, `--json` the report (schema 1), `--badge` a README badge, `--online` refreshes end-of-life dates from endoflife.date and reads the GitHub settings again. Nothing is written in the repo. `--roadmap`: what no converter closes, for Claude Code, sure gaps first then the smallest, each with its why, its places (file and line) and its proof; an approximate detector's places are marked "to confirm", and a false positive is dismissed for good by a waiver on its path (`ion repo waive ID --paths FILE --permanent`). `--roadmap --write` turns the items into tickets of `docs/backlog/backlog.md`, once each. `--rule ID`: that rule only, failing while its gap is open (the proof `/repo:modernize` waits for). `--against REF`: what changed since a commit, the score and the rules closed and opened, in Markdown (what `score.yml` comments on a pull request). Every stack template, the frozen ones included, is scored before each release candidate; the one known gap is `TESTS-PRESENT`, for a Next.js or Astro front alone. Beside other tools: [comparison.md](comparison.md). Everything but `--online` works offline; the screen report ends with the date the grid's data was last checked. |
=======
| `ion repo score [PATH]` | Any repo, made by ion-repo or not, measured against the Ion standard's scored rules in about a second, without a token: a score out of 100 and one per pillar (every rule that applies weighs the same; rules outside the repo's stacks, or with nothing to look at, are left out), the three gaps to close first, then each gap with its reason, where it is, its source and what closes it, and the score again at the end so that a long list does not scroll it out of sight. Waived rules (`waivers.toml`) are shown apart. What the files cannot say, the GitHub settings (the default branch neither force-pushed nor deleted, plus a linear history when the repo does not merge with merge commits; secret scanning and push protection; Dependabot alerts and security updates; private vulnerability reporting on a public repo), is read through `gh` when it is logged in with admin rights on the repo, each gap with the direct link to its settings page; ion-repo never reads, stores nor prints the token. Without that access these rules are left out and the score says the settings are unknown, never a failure. A read is kept a day (`~/.cache/ion-score/forge/`) and skipped in CI, so a setting's detail stays on the owner's machine: the badge, a report to ion-repo and a CI log carry the score and the rule IDs alone. Files are read as they are: a source that is not UTF-8 is decoded (its byte order mark, then cp1252 or latin-1) and listed rather than read as empty, a binary file (a NUL byte in its first 8 KB) and a minified source (a line over 1,000 characters) are left out of the code rules. Coding without an agent is no fault: a rule about agent files (`AI-CONTEXT`) is out of the score, shown as advice only to a repo worked with one (a `.claude/`, `.cursor/`, `.codex/` or `.gemini/` folder), and a map of the repo counts wherever it is written (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md` as well as `CLAUDE.md` or `AGENTS.md`). Stacks the Ion standard does not cover yet (Java, .NET, PHP, Go…), known by a manifest or by their sources alone, are named; when none it covers is found, the score says it rests on the universal rules only. So are known packages no rule covers yet (Celery, SQLAlchemy, React…) and the rules waived again and again. In a terminal, ion-repo then offers to tell ion-repo, showing the exact lines that would leave and nothing else (never code, a path or a private package name): one issue per gap on GitHub, a 👍 when it is already open, a prefilled link without `gh`; "never" holds for the repo, and a line told once is not offered again. `--all` lists every rule and location, `--json` the report (schema 1), `--badge` a README badge, `--online` refreshes end-of-life dates from endoflife.date and reads the GitHub settings again. Nothing is written in the repo. `--roadmap`: what no converter closes, for Claude Code, sure gaps first then the smallest, each with its why, its places (file and line) and its proof; an approximate detector's places are marked "to confirm", and a false positive is dismissed for good by a waiver on its path (`ion repo waive ID --paths FILE --permanent`). `--roadmap --write` turns the items into tickets of `docs/backlog/backlog.md`, once each. `--rule ID`: that rule only, failing while its gap is open (the proof `/repo:modernize` waits for). `--against REF`: what changed since a commit, the score and the rules closed and opened, in Markdown (what `score.yml` comments on a pull request). In a repo whose `agents` leave Claude Code out (a repo that does not say: the machine's), `--roadmap` is a checklist for a person: why, where, and the command that proves each one done. Every stack template, the frozen ones included, is scored before each release candidate; the one known gap is `TESTS-PRESENT`, for a Next.js or Astro front alone. Beside other tools: [comparison.md](comparison.md). Everything but `--online` works offline; the screen report ends with the date the grid's data was last checked. |
>>>>>>> develop
| `ion repo bot [PATH]` | ion-repo-bot's run, what the reusable workflow `bot.yml` calls: on the branch `ion-repo/bot`, started again from the last commit (refused when a person committed on it), `ion repo update` in an ion-repo repo (`--no-update` to skip it) then `ion repo fix` (`--no-workflows` leaves out the commits that write `.github/workflows/`, which `GITHUB_TOKEN` may not push); `--body FILE` writes the pull request's description (the score before and after, the why and points of each commit); nothing when nothing changed. Your tree is never touched. |
| `ion repo modernize run [PATH]` | The roadmap worked unattended: headless Claude Code takes the items of `ion repo score --roadmap` one at a time (never a fleet), each in its own worktree on `chore/modernize-<rule>` from the integration branch. The script, not the session, checks the result: commits on that branch, nothing left uncommitted, the rule met without a waiver, `ion repo check --tests` green; then it pushes the branch and opens a pull request with `gh`, naming the files out of the rule's scope. It never merges. Before starting it prints the plan and the budget, `--item-minutes` of session per item (20) and `--night-minutes` for the night (120, at most 180, the Pro quota's guard), then waits for `ok` typed three times at a terminal (Claude's Bash has none). The session has its own permissions: your user settings are left out (only the project's apply), no MCP server, no subagent nor web; it reads and edits its worktree, commits and runs the repo's checks, anything else being refused, push, merge, switching branch, `gh` and `ion repo waive` among it. The tests it runs are code it may have written: the worktree is no sandbox. It stops the night when Claude fails (quota, login) or when the checks are already red on the integration branch; an item whose branch or worktree is left from an earlier run is skipped; GitHub settings gaps are left to you. `--rule ID` for one item, `--model sonnet\|opus` (sonnet), `--dry-run` prints the plan alone, `--report FILE` for the morning report (default: `~/.local/state/ion-repo/modernize/reports/`). |
| `ion repo modernize log --rule ID --pattern WORDS` | Log the gap a commit closed (`--commit`, default `HEAD`) in `~/.local/state/ion-repo/modernize/log.jsonl`: the points won (score before and after the commit; `--points-won` to give them), the tokens the Claude Code session spent since its last logged gap, read from its transcript (`--tokens-spent`), and the items left on the roadmap. `--pattern` says the technique in a few words (80 characters at most, no path). `run` logs each of its items itself, the failed ones too. A commit is logged once. |
| `ion repo modernize stats [--rule ID]` | What each rule cost (runs, points, tokens, items left, repos, the patterns logged) and the converter candidates: a `(rule, pattern)` pair fixed twice, in one repo or across repos. The default action of `ion repo modernize`. |
| `ion repo modernize propose [--yes]` | Propose each new converter candidate to ion-repo: the exact line is shown (rule, pattern, counts, never code, path or repo name), and only a yes opens an issue on `antoine-tena/ion-repo` (a 👍 on an open one, a prefilled link without `gh`); "never" is remembered on the machine. Without a terminal nothing is sent unless `--yes`, to give only after the user's yes. |
| `ion repo modernize guard` | The scope guard: each modernize commit of the branch (it cites a rule, or the branch is `chore/modernize-<rule>`) is held to the places its rule had before it, their tests, files added next to them, a manifest's lockfile, the backlog and `waivers.toml`; anything else is listed and the command fails. `--base REF` (default: where the branch left the integration branch), `--rule ID` to judge every commit against one rule. A rule that named no place, or more places than the standard lists, is said not judged. Run by `/repo:merge` on such a branch. |
| `ion repo modernize verdict ID --confirmed N --dismissed M [--yes]` | How the "to confirm" places of an approximate rule turned out, fed back to ion-repo with consent: one line (rule, the two counts, the public names of the repo's stacks) added as a comment to the issue `Grid label: ID`. Without a terminal it only shows the line, `--yes` after the user's yes sends it; "never" holds for the repo. |
| `ion repo pause NAME` | Keep the place of the Claude Code session it runs in (`--next` for the next step), in `~/.local/state/ion-repo/sessions/`: the next session start, in any repo, lists it above the first prompt with its age and `claude --resume <id>`; it leaves the list once resumed or its branch deleted. Run by the skill `/repo:pause`. Without `NAME`, proposes names drawn from the work at hand (the branch, the backlog's tickets in progress, the last commit), each with its ready command. |
| `ion repo token SERVICE [--to COMMAND] [--generate [LENGTH]]` | Ask for a secret hidden at the user's own terminal (refuses when stdin is not a terminal, or when the paste is empty or looks like a shell command; trims surrounding spaces and says so), show a mask and its length once pasted, exclude `.<service>/` in `.git/info/exclude`, and save it to `.<service>/token` (mode `0600`) at the main tree's root. `--to COMMAND` pipes the secret into another tool's stdin (`wrangler secret put NAME`, `gh secret set NAME`) without writing to disk. `--generate [LENGTH]` (default 32 chars) generates a random secret on the machine, saves it in `.<service>/token`, and optionally pushes it with `--to` without showing it. |
| `ion repo worktree BRANCH` | Create a work branch in a ready-to-use git worktree (`.claude/worktrees/<name>`, `<name>` with `/` replaced by `-`), without switching the main tree's branch: fetches the integration branch, runs `git worktree add --no-track` (or attaches `BRANCH` if it already exists), ensures `.claude/worktrees/` is ignored, runs `prepare-worktree.sh` (ignored `.env*` files and `.vercel/` links copied from the main tree, the local dev ports of the `.env*` moved by the worktree's offset, the one `ion repo dev` uses, JS dependencies installed, mypy and ruff caches warmed when lockfile and config match) and any `.claude/worktree-setup.sh`, names the running Claude Code session from the branch (never for a subagent, which shares its parent's session: its `PreToolUse` hook notes the branch) in `~/.local/state/ion-repo/sessions/<id>.json` (updated to `<repo>#T-NN: <title>` when `/repo:backlog start` marks a ticket in progress, never overwriting `/rename` or `ion repo pause "<name>"`, shown in the status line and the running-session list, and given to Claude Code's own title by the hooks, as `sessionTitle`, at the next prompt or when the session is resumed; a title you gave yourself is never overwritten), then prints the worktree path. Run by `/repo:worktree`. |
| `ion repo worktree [--json]` | Without a branch: one line per worktree: commits ahead of `origin/<integration>` (fetched first), uncommitted files, running dev servers, last activity (last commit, checkout or uncommitted change) and a verdict (`ready to merge`, `conflicts with …` found without touching a tree, `uncommitted work`, `nothing to merge`), with why it is held (current, locked, in use by a session, open pull request). Every "clean" comes from a real `git status`; one that fails is `not judged`. |
| `ion repo worktree --merge BRANCH…` | Merge the chosen branches, one by one, into the integration branch (`--no-ff`), push each, then remove its worktree and branches when free. A branch with uncommitted files or a conflict, or a release or hotfix, is left as it is and named with its reason; a refused push stops the batch. The main tree never changes branch (a temporary worktree merges when no tree holds the integration branch). Runs no review and no linter: `/repo:merge` does them first. Exit code 1 when a branch was left. |
| `ion repo worktree --delete BRANCH…` | Stop the dev servers and remove each worktree, never by force: one with uncommitted files, locked, current, in use or with an open pull request is kept. The branch goes only once merged, else it stays with its commits. `ion repo cleanup --undo` restores what the last batch removed. |
| `ion repo cleanup [--dry-run] [--undo] [--json]` | Classify every worktree (CI copies included) and leftover local branch as `safe` (merged into the integration branch, clean, pushed), `review` (not merged), or `protected` (dirty, unpushed commits, locked, current, made less than a day ago with nothing committed yet, in use by an open Claude session of any account, or an open pull request on GitHub); a merged `release/` or `hotfix/` branch is `safe` only once `main` holds it, with the disk space each one frees; removes only `safe` ones and records them so `--undo` restores them. `--dry-run` classifies without removing anything; `--json` prints the report as JSON for `/repo:cleanup`. |
| `ion repo backlog [--release NAME] [--archive]` | The map of `docs/backlog/`, computed and never written (`--archive` is the one write: it moves the closed tickets of past months from `done.md` to `done/YYYY-MM.md`, as `ion repo update` does once): production's version read from git (`git describe --tags` on `origin/main`), then each release in version order with its open tickets (ID, priority, status, size, session `<model> <effort>`, `Touches`, title), then the unplanned tickets (one whose `Release` names a missing file says so). `--release` keeps one release, by its name or its version. What `/repo:backlog` reads first, so a session opens only the files of the tickets it works on. A backlog not split yet (a single `backlog.md`) is read the same. |
| `ion repo session TICKET… [--effort E] [--note TEXT] [--agy] [--subagent]` / `ion repo session move [ID REPO] [--undo]` | Print the line that opens a Claude Code session on backlog tickets: `cd` to the repo's main tree, `claude --model <model>` (the claude part of the ticket's `- **Session**: claude <model> <effort> · agy <model> <effort>` line, `sonnet` by default, `opus` when written; the old `sonnet high` form still reads; the highest of several tickets), the effort of that line (else `low` for XS or S, `medium` for M or L; the highest of several tickets; `--effort` overrides), `--name` the ticket's display name (`<repo>#T-NN_vX.Y.Z_<slug>`, its planned release read from `releases/`; several tickets: their IDs), and a short prompt that sends the session to the ticket (the brief), `/repo:worktree <branch>` (the field's, else `<type>/tNN`), `/repo:backlog start`, a failing test for a bug, `/repo:merge`. `--note` adds what only holds at launch (another session on the same files). `--agy` prints instead the equivalent line for Antigravity CLI, `cd <tree> && agy --model <model> --effort <effort> -i '<prompt>'`, from the same brief: the line's agy part, else derived (`opus` gives `gemini-4-neon`, `sonnet` `gemini-4-hydrogen`, the same effort); `ion repo update` writes that part into old lines. `--subagent` (one ticket) prints instead the brief an orchestrator gives the `ticket` subagent (`~/.claude/agents/ticket.md`): the ticket's file, its model and effort, its branch and worktree, the rules that leave the merge and the questions to the orchestrator, and the report to end with; it never merges nor asks the user. A closed ticket is refused, pointing to `done.md`. `move [ID REPO]` files an already-closed Claude Code session started outside a repo (`projects/<launch>/<id>.jsonl` and `<id>/`, under `CLAUDE_CONFIG_DIR` or `~/.claude`) under `REPO`'s project folder (leaving `cwd` inside the transcript untouched, merging split transcripts across a folder rename and `memory/` of a missing folder, never using symlinks) and prints `cd <repo> && claude --resume <id>`; active sessions are refused; without `ID`, offers sessions pointing into a single repo below; a file the destination already has in `<id>/` stays where it was; `--undo` reverses the last move (transcript, `<id>/`, `memory/`) from the journal (`~/.local/state/ion-repo/session-moves.jsonl`). |
| `ion repo frame TOOL SKILL` | Print the two rules that frame an Ion tool's skill answer, `══ ◆ ion · <word> ═…═` and `═…═ /<word>:<skill> ══`, the tool named by its word whatever its plugin is called (`learn`, `ion-learn` and its old name `grog` all give `learn`), as wide as the terminal less 6 columns (Claude Code's bullet and code block padding). Claude's Bash has no terminal, so the width is read from the nearest ancestor process that has one (`/proc`, or `ps` on macOS), 80 columns without any (a cloud session); `--width` sets it. |
| `ion repo eval-skills` | In ion-repo's own repo: check that each skill of the `repo` plugin fires on the sentence meant for it, a thin wrapper over `claude plugin eval plugins/repo`. The cases live in `plugins/repo/evals/<case>/` (`prompt.md`: a user sentence tagged with its skill; `graders/`: a `tool_used: Skill` grader on that skill, or one that allows no skill at all for the should-not-fire cases tagged `none`). Each case is one Claude session on your own quota, so it locks what the defaults multiply: `--runs 1` (default 3), `--ablation none` (the default no-plugin arm doubles the sessions), `-j 1`, `--model opus` (Haiku does not choose its skills as Opus does), `--max-cost-usd` (2 by default), `--no-publish` (the report stays in `plugins/repo/evals/results/`, ignored by git). It runs the cases of the skills changed against `develop`, plus the `none` ones; `--skill NAME` (repeatable) or `--all` choose them. Before starting it prints the cases, the number of sessions and the command, then waits for `ok` typed three times at a terminal; without one (Claude's Bash) it refuses, so you run it yourself. `--dry-run` prints and stops. |
| `ion repo fix [PATH]` | Every gap a script can close, closed on a work branch `ion-repo/fix-<date>` by converters run in a throwaway worktree of the last commit (under `~/.cache/kiln/worktrees`, the installed `node_modules` linked and the `.env` copied for the checks): your tree, uncommitted changes included, is never touched and only the branch remains; a second run the same day takes over its branch when it holds only `ion repo fix` commits, otherwise opens `ion-repo/fix-<date>-2`, one commit per rule with its why and source. The repo's own checks run on the whole repo before and after each converter (`ion repo check --all` in an ion-repo repo, otherwise the lint, type and test commands its manifests declare, at the root and one folder down: ruff, mypy, pytest or a Django project's `manage.py test`, the `lint`, `typecheck` and `test` scripts of a `package.json` run by npm, pnpm, yarn or bun after its lock), each with a 10-minute timeout. Each check runs once before the first converter: one whose tool is missing (named, with how to install it), already red or timed out cannot judge and the summary says which and why; the green ones judge every converter, named in each commit (`Checked: …`). Each commit is proven: the rule's detector runs again (`fixed` when it passes, `partial` when a gap is left for judgment), the whole standard is compared before and after (a converter that turns another rule red is undone, a converter bug), and any error of a converter puts the tree back and the run goes on (`converter bug`). A converter that turns the checks red leaves the batch, never merged red, never dropped: its commit waits on a branch of its own (`ion-repo/fix-<date>-<rule>`), the failing output kept in the git folder, where `ion repo score --roadmap` hands the gap to Claude with its log and the branch. A rule a converter brings into play (the audit a new CI needs) joins the run. Each commit gives the points it won (`Score: 62 → 65 (+3)`), and so does the summary. A converter that touches a `Containerfile` or a `Dockerfile` also builds its image with podman (or docker): one that no longer builds is undone like a red check, unless it did not build before either. A repo with no check found is fixed anyway, each commit marked "unverified: no check found" (or with why none of its checks can judge). mypy checks the `files` its config names, `.` when it names none. Converters: actions pinned by SHA with their exact version in a comment, update cooldown, Dependabot for every ecosystem found (composite actions included), read-only workflow tokens, gitleaks, a minimal CI, the lint, tests and dependency audit (`uv audit`, pip-audit, `pnpm audit` or `npm audit`, also every Monday) an existing GitHub CI lacks as workflows of their own, an outsider's text (`${{ github.event.issue.title }}`) moved out of `run:` into the step's `env:`, a tracked `.env` taken out of git (left on disk, ignored, its keys in an `.env.example`; its secrets stay in the history, to rotate), obsolete backports removed, requirements files alone turned into a uv project (`pyproject.toml`, `uv.lock`, the `requirements` exported back from it), loose requirements compiled to exact versions by uv otherwise, ruff set up with its safe fixes, `@ts-expect-error`, images pinned by digest, Debian 13, a non-root user, compose services hardened (read-only filesystem, no new privileges, capabilities dropped) where each still starts under podman with it (built and started on a throwaway copy, at most 10 minutes, under a progress line), the others named and left as they were, runtimes moved off their end of life. The compressor (rules `DEAD-CODE` and `UNUSED-DEPENDENCIES`, out of the score while in trial) runs only when named: `ion repo fix --rule DEAD-CODE` removes the functions, classes, methods and files nothing calls (vulture, knip), `--rule UNUSED-DEPENDENCIES` the dependencies nothing imports (deptry, knip). Guards keep what a static tool cannot see (a framework's conventions and decorators, an override, a name in a template, a string or a config, code the tests ran, a plugin loaded by its entry points, tests and configs; security, parsing, time zones and text encoding are never touched); each removal is then proven in steps, the type checker then the tests compared one by one with a run before anything was removed, by batches split in halves until the one that breaks stands alone and stays. Without a passing test, nothing is removed. Those that need the network say so before starting. `--dry-run` shows the plan and the diff, nothing written; `--rule ID` for one rule. Ctrl-C stops it cleanly (throwaway copies and containers removed, the commits already made kept on the branch, exit code 130). Ends with the score before and after, and the points of each rule. `ion repo update` runs the same converters after the template, in place, left uncommitted with the template's changes for review, frozen and kept files untouched. |
| `ion repo doctor [--fix]` | Check the machine (git, uv, gh login, pnpm, podman or Docker — podman recommended, rootless and without a daemon, Java, prek or pre-commit, ion-repo release, Claude plugin) and the current repo (a venv moved with its repo, `node_modules` behind the lockfile, the GitHub rulesets "Protection main" and "Protection develop": a warning with `ion repo publish` when gh is logged in and one is missing or not enforced, or when GitHub refuses to list them, a private repo on a plan without rulesets; with `production=false`, also when `main` holds more than its initial commit or its ruleset still lets the admin push); each problem comes with the command that fixes it. Changes nothing without `--fix`. `--fix` lists what it can repair safely, asks one confirmation (`[y/N]`), then applies it: a missing pre-commit hook or hook runner (prek), the Claude plugin not enabled (`ion repo install --machine`, when Claude Code is there), ion-repo behind its latest release (last, never for a tool installed from a checkout). The others keep their command and link; a fix that fails does not stop the others and the command then fails. Outside a terminal, nothing is changed. |
| `ion repo ci [commit]` | Replay the repo's GitHub CI locally against throwaway PostgreSQL/Redis (podman or Docker, podman first), and push the verdict as a git note (first line `ion-repo ci: success` or `failure`, what `scripts/ops/lib/green-ci.sh` accepts before a deployment; written `kiln ci: …`, the earlier name, while the repo's own script reads only that one, until `ion repo update`) (`--skip <job>`, `--no-push` to keep the note local, `--keep` the commit's worktree, `--cold` to ignore the tool caches and cached job verdicts kept between runs, `--status` for the verdict only, or where an interrupted run stopped; `ion repo ci status` for the progress of the run in progress). For a week, a job whose files did not change keeps its green verdict (`~/.cache/ion-repo/ci/verdicts/`, `unchanged since <commit>` in the note): the back's and the front's jobs are keyed on the whole repo minus the other's folder, `docs/` and the root's Markdown; audits, the secret scan and the charter always run (and `scripts/ops/lib/green-ci.sh` accepts a green verdict for the same git tree). A job of an ion-repo workflow that cannot be replayed makes the verdict a failure; only a third-party workflow may stay not replayed. `infra.yml` jobs are replayed step for step (podman builds under a per-run tag removed afterwards, actionlint, shellcheck, Caddyfile, compose config). `sbom.yml` is replayed too, both bills of materials generated in the commit's worktree (`--keep` to read them; the backend's environment apart from the tested one), informative as on GitHub: a red one is written `FAILED …, informative` in the note and the verdict stays green. An inline end-to-end job with its own PostgreSQL and Redis is replayed after the front's build. A private repo runs its CI this way by default (`ci_runner: local`): no GitHub minutes spent; a public one runs on GitHub, free. `ion repo set ci_runner=github` switches. Each job's duration is kept per repo beside `logs/` (`~/.cache/ion-repo/ci/durations/`): while it runs, `ion repo ci` (and `ion repo ci status`) prints `NN % · ~MM min left` after each step and at least every minute (parallel lanes counted by their longest, or steps done/total on a first run), and the status line shows `CI 42%` from `~/.cache/ion-repo/ci/<repo>-<commit>.progress`, which it rewrites after each step and removes at the end. `ion repo ci --fix [commit]` hands a red replay to headless Claude Code (`claude --print`, Sonnet) until green: nothing starts before you, at a terminal, have typed `ok` three times; it works on a new branch `fix/ci-<commit>` in its own worktree under `.claude/worktrees/`, never on the integration branch nor in your tree, reading and editing files without a shell; `ion repo ci` commits each attempt and replays the whole CI, no job keeping an earlier verdict (`--skip`, `--cold` apply; the verdicts of the attempts stay local). Bounds: `--attempts N` (3, at most 10), `--budget USD` (2 dollars in all, passed to each session as `--max-budget-usd`; a session that does not say its cost counts for all it was given) and 20 minutes per session; a session that changes nothing stops the run. A commit that touches a test says so (files, and the reason Claude gave), as it does a check's settings (`pyproject.toml`, `package.json`, a test or lint config); a change to `.github/`, `.claude/`, `.pre-commit-config.yaml`, `charter.toml`, `waivers.toml`, `.gitattributes`, or gitleaks' or oasdiff's settings stops the run, left uncommitted for you to judge. Green, the worktree is removed and the branch is yours to read and merge. |
| `ion repo contract` | Django + Nuxt: export `openapi.json` (ion-repo's `export_openapi`, otherwise drf-spectacular's `spectacular` in a DRF repo ion-repo did not generate) and regenerate the front's API types (`pnpm generate:api`, skipped and said when the front has no such script). |
| `ion repo completion [bash\|zsh\|fish]` | Print a shell completion script (`bash` by default, `zsh`, or `fish`) built from the parser; enable it with `eval "$(ion-repo completion bash)"` in `~/.bashrc`, `eval "$(ion-repo completion zsh)"` in `~/.zshrc`, or `ion-repo completion fish \| source` in `~/.config/fish/config.fish`. |
| `ion repo open <url\|path> [--with BROWSER]` | Open a page, file or folder on the person's desktop (`open` on macOS, `xdg-open` on Linux, and on WSL the Windows default browser, Explorer for folders via `wslpath -w`, or `--with firefox` found in Windows `App Paths` registry keys); fails without opening anything when a local path is missing. |
| `charter` | Check the repo against its `charter.toml` (`--detail`, `--unverified`, `types`, `coverage`, `file <path>`, `introduced [--bans] <before> <file>…` = what those files gained since their copies in `<before>`, for the Stop hook, `versions`, `migrations [files]`); `charte` is its former name. |

When a newer ion-repo release is out on the machine's channel, a command typed in a terminal ends by offering to install it, saying how many new scored rules it brings when its release note's quality sheet announces them (GitHub asked at most once a day; after a no, the same release comes back a week later). Not in Claude Code, whose session start asks instead, not in `ion repo doctor`, not for a tool installed from a checkout; `ION_REPO_NO_UPDATE_CHECK=1` turns it off. In a repo behind that release, the command also ends by offering `ion repo update` (at the pace of `update-reminders`, weekly by default), even when ion-repo runs from a checkout: a yes runs it on a branch and merges when checks pass, a conflict sends to `/repo:update`.

`ION_REPO_ENGINE=ion-render` (experimental, until ion-render's parity is proven) renders and updates the template with `ion-render`, which must then be on the `PATH`, instead of Copier, the default. It refuses today's template (`_exclude` is not supported yet): leave the variable unset for real work. The pieces of other Ion tools stay on Copier.

Release channel of the machine (`ion repo set channel=…`): `public` (promoted releases, soaked and CI-verified, the default), `beta` (release candidates too, open to anyone: CI-verified on macOS and e2e tests, but not yet soaked) or `edge`, for ion-repo's own development (risks: `develop` takes merges checked by linters only, before CI runs at release): the tool runs ion-repo's `develop`, ion-repo's checkout, in the code directory, one of its folders or one level further, installed editable (`uv tool install --force --editable ~/code/kiln`), so a merge into `develop` is live at once, without a release (its dependencies too: when the checkout's `pyproject.toml` asks for a version the tool lacks, the next command installs the tool again from the checkout, then runs); `ion repo update` takes the template at the tool's pushed commit.


<p align="center">
  <img src="assets/ion-repo-grid.svg" alt="ion repo standard: the rules ion-repo stands behind, by theme, each with its level" width="680">
</p>
<p align="center"><i><code>ion repo standard</code>: the rules ion-repo stands behind today; <code>ion repo standard &lt;ID&gt;</code> shows one in full, as in the README.</i></p>

### What `ion repo new` asks

Two doors: **quick** (the default) and **tailored** (`--tailored`, about five minutes). An option
already given is never asked. Outside a terminal, with `--defaults`, or when the options say the
type (or the stack), the size and the language, nothing is asked and nothing is read from your
profile: the options and the template's defaults decide.

- **Quick:** what you build; what it is for, in one sentence (`description`, and the north star of
  the backlog unless `--goal`); who uses it, who works on it, what happens if it breaks (the size);
  private or open source; the language, once per machine.
- **Tailored:** the same by section, each skipped with `s`: you (ship or learn, Claude's autonomy,
  the languages of comments and commits), the project, people, risks (who is told, personal data,
  payments), the stack advised with its reason and its alternatives, operations (server, Vercel,
  domain, budget, backups), openness, ion-repo's settings.

| Answers | Size |
|---|---|
| Several teams | `large` |
| Money or data lost if it breaks; or the public uses it and a break is annoying | `medium` |
| Me, alone, nothing serious | `tiny` |
| Anything else | `small` |

`?` means "I don't know": ion-repo's choice. An answer changes a generated file, or is written in the
"Project context" section of the project's `CLAUDE.md`, which is yours from then on. Open source
brings the MIT license, `CONTRIBUTING.md` and the CI on GitHub; the GitHub repo is still created
private, the next steps give the command that opens it. A numbered recap closes both doors, with
what is about to be generated: Enter generates, a number changes its line. Interrupted (Ctrl-C),
the answers are kept in `~/.local/state/ion-repo/new-drafts/` and offered back for the same name.
In a folder that is already a repo with code, `ion repo new` offers `ion repo adopt` instead.

### Your profile

What you know, box by box (languages, their frameworks, databases, package managers, container
engines), each `well`, `little` or `learn`, and whether you are a developer. Offered once, at
`ion repo install` for the machine or at the first `ion repo new`, ticked from the repos of your code
folder; changed by `ion repo set profile`. It stays in `~/.config/ion-repo/config.toml`, never in a
repo. `ion repo new` advises a stack within what you know well, or want to learn; Claude Code reads
it in every session from `~/.claude/rules/ion-repo-profile.md`, which ion-repo writes and removes. A
box without a template yet gives the link of a prefilled issue; nothing is sent by itself.

## Size

Worked out by `ion repo new` from three concrete questions ([What `ion repo new`
asks](#what-ion-repo-new-asks)), or given by `--size`. Four levels, from smallest to largest (before kiln 0.4.10, `spark`, `ember`, `flame` and `blaze`, still
read and converted by `ion repo update`):

| Level | Project |
|---|---|
| `tiny` | a script, a personal tool, a one-off analysis |
| `small` | a small app or site, one or two people, low stakes (default) |
| `medium` | a production app, real users, several contributors |
| `large` | several teams or services, high stakes |

The size is written in `.claude/rules/ion-repo/project.md` and sets defaults for the following
questions: from `medium` up, podman containers are pre-selected. It is changed with
`ion repo set size=…` and shown by `ion repo status`.

## Recommended stack

The project type picks a stack, which you can change with `--backend` and `--frontend` (or
in the recap), or later with `ion repo set backend=… frontend=…`.

| Project type | Recommended backend | Recommended frontend |
|---|---|---|
| Full app (`app`) | Django + Django Ninja | Nuxt + Vue |
| API only (`api`) | FastAPI | none |
| Content site (`site`) | none | Astro |
| Data dashboard (`dashboard`) | Python data (polars, marimo, Plotly) | Streamlit |
| Data analysis (`analysis`) | Python data | none |
| CLI tool (`cli`) | Python tool (`cli`: argparse, installable command) | none |
| Desktop app (`desktop`) | none: its core is in Rust | Tauri 2 + React (`tauri`: `frontend/src-tauri/`, Windows and macOS installers) |

Backends: `django`, `fastapi`, `data`, `cli`, `java`, `none`. Frontends: `nuxt`, `next`, `astro`,
`vite-react`, `tauri`, `streamlit`, `dash`, `none`. Every combination is generated and verified by
tests.

**Django and Nuxt: full. The others: frozen, maintained.** All stacks stay generated and tested,
but new grid rules go to Django and Nuxt first until they reach the top of the grid; universal
rules (CI, containers, supply chain, secrets) score them all.

`java` is not recommended for any type: Java 25 with no framework, built by Maven through its
`./mvnw` wrapper (pinned version and SHA-256 checksum), JUnit 6 tests, JaCoCo coverage, enforcer
rejecting dynamic versions. `ion repo update` does not bump its dependencies: versions in `pom.xml`
are changed by hand.

## Settings

Every answer of the template, shown by `ion repo set` and changed by `ion repo set key=value` (the repo
is re-rendered, on a work branch: `chore/ion-repo-set`, opened by ion-repo on `main`, `master` or `develop`):

| Key | What it sets |
|---|---|
| `name`, `title`, `description` | Short name (packages' prefix), displayed title, one sentence. |
| `project_type`, `size` | What you build (`app`, `api`, `site`, `dashboard`, `analysis`, `cli`, `desktop`: a Tauri app, `frontend=tauri`) and how big the stakes are (`tiny`, `small`, `medium`, `large`): the stack and the rules follow. |
| `backend`, `frontend`, `backend_dir` and `frontend_dir` (the back's and front's folders, `backend` and `frontend` by default; `.` for the root), `podman` | The stack (see [What you get](../README.md#what-you-get)) and podman containers. |
| `language`, `language_comments`, `language_commits`, `language_docs`, `language_tickets`, `language_ui` | The team's language, and per use when they differ. |
| `owner`, `team` | GitHub account owning the repo, and the team's logins (reviewers). |
| `claude_plugin` | The repo's own Claude Code plugin: `plugins/<plugin_name>/` (manifest, a first `run` skill to replace), its catalog `.claude-plugin/marketplace.json`, a check that Claude Code would load it, and the plugin enabled in the repo's sessions from its GitHub repo at `main`. Elsewhere: `claude plugin marketplace add <owner>/<name>`. It ships beside a command-line tool (the check is a test of the backend), or alone: `backend=none` and `frontend=none` are valid only with `claude_plugin=true`, for a repo of skills and text assets with no code (no backend folder, no language job, hook or rule; the check is the charter's `claude-plugin` ban, [PLUGIN-LOADS]: catalog, manifests and each skill's front matter, run by `ion repo check`, pre-commit and CI). `ion repo new --backend none --frontend none` creates one, with `plugin_root`; `ion repo set backend=none` turns a tool that already has its plugin into one. Without code, the charter holds no code rule (personal data, secrets, AI; git in `project.md`) and `ion repo ci` replays the charter and the secret scan even without a `ci.yml`. |
| `plugin_root` | A plugin without code that is the repo itself: `.claude-plugin/` (catalog with source `./`, manifest) and `skills/` at the root, no `plugins/` folder. With `ci_runner=local`, no `.github/`: pre-commit runs gitleaks on each commit, `ion repo ci` scans the history. On by default for `ion repo new` without code. An existing repo first moves `plugins/<plugin_name>/` to its root (`git mv`, commit), then `ion repo set plugin_root=true` (refused until then), and deletes the `.github/` files left behind. Its README is the project's own from then on. |
| `plugin_name` | The name of that plugin, what its skills are typed with (`/<plugin_name>:…`). By default the project's name without the `ion-` prefix of the Ion family: `ion-host` ships the plugin `host`, `/host:domain`, in the catalog `ion-host`. A new `name` or `plugin_name` moves the package's folder (`backend/<package>/`) and the plugin's, each file merged at its new path: what the project removed stays removed, its own files follow, and what cites the old names (imports, paths, skills, the name in the code and the text) is rewritten; a kept `pypi_name`, folder paths, URLs and file names (`ion-host.toml`, which the projects using the tool may hold: the update lists them, to rename by hand with the old name read as a fallback) stay, and a one-word name follows only when quoted or in a code span. |
| `pypi_name`, `pypi_publish` | A command-line tool's package name on PyPI (the command keeps the project's name) and explicit opt-in to publish it (`pypi_publish`, `false` by default so a private tool with `pypi_name` set does not publish on a tag). When `pypi_name` is set and `pypi_publish=true`, `.github/workflows/pypi.yml` builds and publishes it at each release tag `vX.Y.Z`, its version taken from the tag, with build provenance on a public repo; it publishes with the PyPI token in the secret `PYPI_TOKEN` of the `pypi` environment (`/repo:token`), otherwise through trusted publishing (the publisher declared once at https://pypi.org/manage/account/publishing/: repository, workflow `pypi.yml`, environment `pypi`). Empty `pypi_name`, the default: not published. |
| `license` | The license of a repo going public, as an SPDX ID: `MIT` writes `LICENSE` at the root (the year the repo was created, its `owner`), `license = "MIT"` in each `pyproject.toml` and a License section at the end of the README. Empty, the default: no license, the repo stays all rights reserved. |
| `java_package` | Root package of the Java sources. |
| `timezone` | Time zone of the project's calendar notions (dates are stored in UTC). |
| `worker` | Out-of-request work of a Django backend. `none` (the default below a large project): the template ships its own light path, a `jobs` app (an `OutboxEvent` table written in the caller's transaction, an APScheduler whose jobs live in the database, a heartbeat that the `scheduler` container's probe reads, a generic registry of day-before reminders, the nightly erasure of inactive accounts once `DJANGO_PRIVACY_RETENTION_DAYS` is set) and `mailing.deferred.send_after_commit` (a mail sent after `transaction.on_commit`); the `scheduler` service is in `compose.yaml` and in the VPS stack. `celery` (the default of a large project): the Celery chain the rules describe, which the project builds itself, the template shipping none of it. |
| `agents` | The coding agents the instructions are laid for: `claude` (the default, and what a repo that never said keeps: `CLAUDE.md` alone), `codex`, `cursor`, `gemini`, `copilot`, several with commas, or `none`. Any other answer than `claude` alone gets `AGENTS.md`, which Codex, Cursor and Copilot read: the repo map, and where the rules are (`.claude/rules/`, plain text for every agent). `CLAUDE.md` and `GEMINI.md` then only import it (`@AGENTS.md`), for who uses them. Without `claude`, no `.claude/settings.json`, `hooks/`, `plans/` nor `skills/`. `ion repo set agents=…` moves the project's own text from one file to the other, both ways; a file kept as the repo's own is never overwritten. |
| `payments` | Optional payments module of a Django backend (`worker=none`), off (`none`) by default. `stripe` or `helloasso` sets the default `PAYMENT_PROVIDER` while keeping the other in reserve: `payments` app with integer-cent money helpers (`payments.money`), Stripe and HelloAsso v5 clients, verified webhooks recorded in `WebhookEvent` and routed through the `jobs` Outbox, and idempotent refunds (`payments.refunds`, `payments.helloasso_refunds`; a HelloAsso refund is paid back by hand, and its outcome says so). The checkout itself, which reads `PAYMENT_PROVIDER` to open the payment, is the project's to write. |
| `booking` | Reservations of a resource (a room, a person, a table) in a Django backend, off (`false`) by default, refused without `podman=true` (PostgreSQL). `true` ships the `booking` app: `Resource` and `Booking` (migration `0001`, which creates `btree_gist`), `POST /api/bookings` for a signed-in user (`201`; `409 SLOT_ALREADY_BOOKED` for two overlapping slots of one resource, refused by a PostgreSQL exclusion constraint, ranges `[start, end)`; `404 RESOURCE_NOT_FOUND`), the admin, the export of a person's bookings, a `lock_timeout` of 5 s on the connection, and `tests/test_booking.py`, two requests at once included. The project's tests then replay the migrations (no `--nomigrations`). Resources are created in the admin. |
| `serena` | Serena for Claude Code (symbol navigation on big codebases). |
| `production` | `true` by default. `false` for a repo with no production (a mockup, documentation): `main` stays the initial commit, all the work is on `develop`, no `/repo:release`, `ion repo version` refuses, the `Protection main` ruleset has no admin bypass and forbids force pushes, and `ion repo doctor` warns when `main` holds more than its initial commit. Refused with `deploy=vps`. |
| `compact_window` | Claude Code's sessions: the context size, in tokens, at which a conversation compacts (`400000` by default, as every message re-reads the whole context; `1000000` keeps Claude Code's own; `claude --autocompact 1M` lifts it for one launch). |
| `stop_check` | What stops Claude from calling a task done, in the files the session edited (`stop_check.py`): `all` (default, the charter's bans and ratchets), `bans`, or `off`. |
| `deploy`, `vps_host`, `api_domain`, `vps_port`, `vps_db_port`, `site_url`, `deploy_branch`, `frontend_deploy` | Production: a hardened VPS (SSH host, API domain, the API's and the database's ports on 127.0.0.1 for a server shared with other projects, site address, deployed branch) for a Django backend, or for a Streamlit or Dash front alone (its image behind Caddy, no database), and a Nuxt front on Vercel. |
| `north_star` | The goal that orders the priorities of `docs/backlog/`. |
| `ci_runner` | Where the CI of a release branch runs: `local` (`ion repo ci`, no GitHub minutes, a private repo's default) or `github` (free for a public repo). |
| `desktop_macos` | A Tauri app only: `false` builds and tests on Windows alone, `tauri.yml` getting `runners: '["windows-latest"]'` (`true` by default: Windows and macOS). |
| `linux_sidecar_bin` | A Tauri app only: name of a binary of its Rust core that `tauri.yml` builds for Linux x86_64 (musl) and puts in `src-tauri/resources/` before each installer, for an app copying it into WSL (empty by default: no Linux job). Passed to the workflow as its `linux_sidecar_bin` input. |
| `update_bot` | ion-repo-bot: `off` (the default: a private repo pays its GitHub minutes), `weekly` or `monthly`; see [ion-repo-bot](#ion-repo-bot). |
| `statusline_ci`, `prod_health_url` | Claude Code's status line: CI state, and production's health probe. |
| `large_files` | Heavy files the repo keeps on purpose (a site's film), by their exact path from the root, as a list or `a,b`: pre-commit's 1 MB ceiling (`check-added-large-files`) lets them through, and only them. |
| `protected_branches` | Integration branches guarded beside `main` (always guarded), `develop` by default; a team that integrates elsewhere names its own (`dev,prerelease`), as a list or `a,b`: pre-commit's `no-commit-to-branch` and Claude's branch guard refuse a commit on them. |

## What a generated repo holds

- **Opinionated tooling, no `pip`, no `docker`:** uv for Python, pnpm for JavaScript, podman
  for containers; ruff, mypy (strict), pytest + coverage floor, ESLint, pre-commit (which also
  refuses commits on `main`/`develop`).
- **Fast, strict tests:** a Django backend's pytest runs in a random order (pytest-randomly; the seed
  is printed, `--randomly-seed=N` replays it), under a 60 s timeout, with `--strict-markers` and the
  test database built from the models (`--nomigrations`; the CI applies the migrations on an empty
  database, a test of a migration runs with `--migrations`). `quarantine` (a known flaky test,
  rerun twice, listed by `-rR`) and `money` (never rerun, even quarantined) are the declared
  markers. Its migrations are rendered to PostgreSQL without a database and linted by squawk
  (`charter migrations`, the `migrations-squawk` pre-commit hook on changed migrations; the rules
  left out sit in `.squawk.toml`, generated once and the project's from then on). A Nuxt front has
  Vitest with one `vitest.config.ts` and two projects, `unit` (Node) and `nuxt` (`*.nuxt.spec.ts`);
  every front's Vitest tests shuffle (`--sequence.seed=N` replays an order).
- **CI on GitHub Actions** that calls ion-repo's reusable workflows — so fixing CI once in ion-repo
  fixes it everywhere. They are pinned to the release's commit SHA, its tag in a comment, and
  the workflow token only reads the repo.
- **A repo that passes ion-repo's own standard:** `ion repo score` gives a new project 100 (once `ion repo new`
  has locked its dependencies; a Nuxt, Next or Astro front with no backend ships a smoke test of its
  built site). Dependabot for each
  ecosystem, weekly, after a 7-day cooldown; container images on Debian 13 pinned by digest;
  compose services read-only, every capability dropped, with health checks.
- **A project size** (`tiny` → `small` → `medium` → `large`) that tunes defaults: a weekend
  script doesn't get the same ceremony as a multi-team service.
- **Agent-ready instructions:** ion-repo's rules for Claude in `.claude/rules/ion-repo/`, with stable
  rule IDs the `charter` engine can check; each stack's rules load only when Claude touches its
  files. The root `CLAUDE.md` belongs to the project. `.claude/` is laid out one way everywhere:
  `settings.json`, `skills/`, `rules/`, `hooks/` (their scripts) and `plans/` (plan mode's
  plans, `plansDirectory`) are committed; `settings.local.json`, `worktrees/`, `memory/` and
  `sessions/` stay on each machine, ignored by git.
- **Shared tooling:** `.claude/` (plugins and `ION_REPO_*` variables, `KILN_*` still read),
  `.vscode/`, `.editorconfig`, `.gitattributes`, `.gitignore`, a pull request template,
  `CODEOWNERS` and pre-commit (ruff, ESLint, charter, no commit on `main` or `develop`).
- **A GitHub repo, by default** (`--no-github` to do without): private, with `main` locked (the
  initial commit only), `develop` protected (no deletion, no rewrite) and Dependabot's security
  fixes on.
- **Optional production setups:** a hardened VPS deployment for Django (Caddy with automatic
  TLS, read-only containers, one image per commit, automatic rollback, daily backups with
  restore tests, the project's S3 buckets copied off the server too) and Vercel deployment for Nuxt fronts.
- **A backlog** (`docs/backlog/`: a file per typed `<repo>#T-NN` ticket in `tickets/`, its priority a field; a file per planned release in `releases/`, each ticket line ending with the command that opens its session; `README.md` the index, with the next free ID; `how-to.md` the format; `done.md` for the current month and `done/YYYY-MM.md` for past ones, `rejected.md`, `urgent.md`; in English, skill `repo:backlog`) that Claude Code's status line counts. `ion repo update` splits a former single `backlog.md` into it, no line lost.

The template lives in [`template/`](../template/), rendered by
[Copier](https://copier.readthedocs.io): each project keeps its answers and the template version
it started from in `.copier-answers.yml`, so updates can be merged without overwriting local
changes.

## Self-hosted VPS deployment

`deploy=vps` (`ion repo new --vps root@<address>`, or `ion repo set deploy=vps` later), for a
Django backend with podman, adds a proven production setup:

- `config/vps/`: production stack (PostgreSQL and gunicorn, read-only filesystem), Caddyfile
  (automatic TLS), switch script run as root on the server (one image per commit, migrations,
  automatic rollback if the new version fails to answer), `deploy` user restricted to that command,
  daily and pre-switch backups (optional off-server restic copy, with the S3 or R2 buckets listed
  in `/opt/<name>/backup.env`, read with a read-only key), weekly restore test, restart of
  unhealthy containers (systemd units);
- `scripts/ops/`: `deploy-backend.sh` (`--dry-run`, `--rollback`) and `smoke-test.sh`, run from
  the workstation; the server receives the code as a git bundle, with no access to the repo;
- `docs/operations/production.md`: server setup, deployment, rollback, backups.

A Streamlit or Dash frontend with no API (`data` or `none` backend) gets its own version: its
single image behind Caddy (websockets included), `/_stcore/health` probe for Streamlit, switch and
rollback via `scripts/ops/deploy-frontend.sh`, with no database or backup. Vercel remains for Nuxt.

Settings: `vps_host`, `api_domain`, `vps_port`, `vps_db_port`, `site_url`, `deploy_branch` (via
`ion repo set`). Regardless of deployment, the Django backend image serves gunicorn and its static
files (WhiteNoise) without migrating at startup, and `/api/health` returns the running version.

## Frontend on Vercel

`frontend_deploy=vercel` (Nuxt frontend, `ion repo set frontend_deploy=vercel`) adds
`scripts/ops/deploy-frontend.sh`: `vercel --prod` uploads files from the workstation; the script
only allows it from `develop` up to date with `origin`, a clean frontend with no local changes,
and green CI (`SKIP_CI=1` in an emergency). The Vercel project is linked once with `vercel link`.

## Dependency updates

`ion repo update` runs compatible updates: uv stays within `pyproject.toml` bounds (same major
version), pnpm only bumps dependencies that keep their major version and prints the rest.
`ion repo update --major` raises bounds to the latest version, takes the latest pnpm versions, and
updates pre-commit hooks. Checks always follow: an upgrade that breaks something is reported before
committing. Between updates, Dependabot proposes new versions weekly after a 7-day cooldown;
ion-repo's workflows only move forward through `ion repo update`, which converts what changes with
them.

## Fleet of sites

`ion repo new <name> --fleet` creates one repository for many small Astro sites, instead of a
repository per site: one lock, one CI, one read key, one `ion repo update`.

| Path | What it holds | Whose |
|---|---|---|
| `core/fleet.toml` | The `case` values, the `formula` values with the weight each allows, the allowed and the tracker hosts | the fleet's, never rewritten |
| `core/package.json` | The core's version | the fleet's |
| `core/components/`, `core/styles/` | What every site shares | the fleet's |
| `core/templates/site/` | The starting site, copied to `sites/<slug>/` | the fleet's |
| `core/tooling/`, `core/config.mjs`, `package.json` | Build, checks, dependencies | ion-repo's, kept current by `ion repo update` |
| `sites/<slug>/` | One site: `site.toml`, `src/`, `public/` | the site's |

`site.toml` has `slug` (the folder's name, and the Cloudflare Worker's), `formula`, `case`,
`languages` (the first served at the root, the others under `/<code>/`), `core` (the current core
version, or an older one that has its git tag), `studio` (an `https://` address) and `url` (the
site's public address, passed to Astro as `site`: canonical links and absolute sharing images come
from it; a site with no address yet leaves it out). There is no command that adds a site: the tool
that creates one copies the skeleton and writes its `site.toml`.

Each site is checked: `site.toml`, `astro check`, the build, the weight of each page (what it
loads when it opens: text compressed, images and fonts as they are, deferred images and the fonts
of other alphabets left out), no tracker (no other host than the allowed ones and the site's
`studio`, no known tracker named in a script; a call a script builds at run time is not seen),
and every page in every language. `ion repo check` runs them on the sites the branch changed; a
change of `core/` (the starting site apart) or of the lock reaches every site, as `--all` does.
`pnpm dev <slug>` runs a site, `pnpm build <slug>` builds it into `sites/<slug>/dist` with its
`wrangler.jsonc`.

**Older cores.** Each core version is tagged `core-vX.Y.Z`: `pnpm core:tag` tags HEAD with the
version of `core/package.json` (once per version, nothing pushed: `git push origin core-vX.Y.Z`).
A site whose `core` is a tagged version older than the current one stays on it. It is built apart,
from `core/`, `package.json`, the lock and the other root files of that tag, installed once per
tag under `.fleet/` (ignored by git), beside the site's own folder as it is today; `dist` comes
back to `sites/<slug>/dist`. The checks, their budgets and `core/fleet.toml` stay today's. `pnpm
build`, `ion repo check` and `ion repo check --site` do this by themselves; `pnpm dev` refuses a
pinned site. A `core` that is neither the current version nor a tag fails the `site.toml` check
and names the tag it needs. `ion repo check` no longer rechecks the pinned sites when the shared
code (`core/` besides the starting site, `core/tooling/` and `core/fleet.toml` apart) or the lock
changes; a change of `core/tooling/` or `core/fleet.toml` still reaches every site, since the
checks are today's. The generated `ci.yml` fetches the tags (the `fetch_tags` input of `pnpm.yml`).

**Leaving the fleet.** `pnpm export:site <slug> <folder>` writes the same assembly to a standalone
folder: the site, the core it is pinned to (its tag, or today's core) with that core's lock and
`.gitignore`, and nothing of the other sites. `pnpm install`, then `pnpm build <slug>`, builds the
same `dist` there.

A fleet is chosen when the repository is created: its stack does not change with `ion repo set`.

`ion repo preview --site <slug>` builds one site (a pinned core included), then runs `wrangler
versions upload --name <slug> --preview-alias <alias>` with the fleet's wrangler: a version of the
Worker with its own address, while production stays as it is (never `wrangler deploy`). The alias
is the branch's name made valid for Cloudflare, with a short hash: the same at each run, one per
branch. The Worker must exist already (a version cannot create it) and have its Preview URLs on.
Wrangler authenticates by itself, with `wrangler login` or `CLOUDFLARE_API_TOKEN` in the shell:
ion-repo reads, stores and prints no token. With `--json`, standard output carries
`{"slug": "<slug>", "address": "https://…"}` alone, and the build's and wrangler's output go to
standard error, the last line saying what failed. Exit codes: 0, 2 for an unknown site, 1 when the
build or the upload failed.

## Reusable GitHub workflows

ion-repo's workflows work from any repository, ion-repo-generated or not:

```yaml
jobs:
  backend:
    uses: antoine-tena/ion-repo/.github/workflows/django.yml@v0.4.17   # an ion-repo release tag
```

Never `pip` nor `docker`: uv for Python, podman for containers (test databases included),
podman-compose installed by uv. Cite an exact release tag.

| Workflow | Role |
|---|---|
| `django.yml` | Django backend: ruff, `charter types`, missing migrations, migrations applied to an empty database, pytest (schema built from the models) and coverage, against PostgreSQL and Redis started by podman. |
| `python.yml` | Any uv project (FastAPI, data, Streamlit, Dash): ruff, mypy, pytest with a coverage floor; PostgreSQL optional. |
| `maven.yml` | Java backend: `./mvnw verify` (strict compilation, JUnit, JaCoCo coverage floor) on a Temurin JDK. |
| `pnpm.yml` | pnpm front (Nuxt, Next.js, Astro, Vite + React): the `package.json` scripts in order; pnpm read from `packageManager`; `fetch_tags` fetches the git tags too (a fleet builds a site pinned to an older core from its tag); `manager: npm` for an adopted repo locked by `package-lock.json` (`npm ci`, `npm run`). |
| `tauri.yml` | Tauri app, built natively on Windows and macOS runners: rustfmt, Clippy, `cargo test` over the whole workspace, the same tests on Linux beside them, then the installers (`.msi`, `.exe`, `.dmg`) as artifacts; Rust read from `rust-toolchain.toml`. With the `linux_sidecar_bin` input (the setting of the same name, `ion repo set linux_sidecar_bin=<binary>`, empty by default), a Linux job first builds that binary of the Rust core for musl and each installer embeds it in `src-tauri/resources/`. |
| `charter.yml` | The rules of `charter.toml`. |
| `security.yml` | `uv audit`, `pnpm audit`, and OSV-Scanner for a Maven project and each `Cargo.lock`. |
| `secrets.yml` | Committed secrets (gitleaks, pinned and verified version). |
| `api-contract.yml` | `openapi.json` and front types in step with the code; no route broken against production's schema (`breaking-base`, `main` by default, empty to skip; oasdiff run by podman, tuned by `oasdiff-levels.txt` (severities) and `oasdiff-ignore.txt` (accepted breaks) at the project's root). |
| `infra.yml` | Images (`podman build`), actionlint, shellcheck, Caddyfile, compose (podman-compose). |
| `sbom.yml` | CycloneDX bills of materials of the back and the front. |
| `mutation.yml` | Mutation testing (mutmut), never blocking. |
| `vercel.yml` | Front deployment on Vercel. |
| `bot.yml` | ion-repo-bot: `ion repo update` and `ion repo fix` as one pull request kept up to date (below). |
| `score.yml` | On each pull request, what it changes to the `ion repo score`, as a comment. |

`charte.yml`, `securite.yml` and `contrat-api.yml`, their names before 0.4.0, relay to the new
ones. See [`.github/workflows/`](../.github/workflows/).

Actions: `actions/charter` (installs ion-repo and `charter`; `actions/charte` forwards to it),
`actions/services` (PostgreSQL and Redis via podman, sets `DATABASE_URL` and `REDIS_URL`).

### ion-repo-bot

The Ion standard's fixes as one pull request, on a schedule ("Dependabot for your methods"). Paste this
in any repo:

```yaml
# .github/workflows/ion-repo-bot.yml
name: ion-repo-bot
on:
  schedule:
    - cron: "0 6 * * 1"
  workflow_dispatch:
permissions:
  contents: read
jobs:
  bot:
    permissions:
      contents: write
      pull-requests: write
    uses: antoine-tena/ion-repo/.github/workflows/bot.yml@v0.4.17
    secrets:
      token: ${{ secrets.ION_REPO_BOT_TOKEN || secrets.KILN_BOT_TOKEN }}  # optional, see below
```

Every run starts the branch `ion-repo/bot` again from the default branch: `ion repo update` in an ion-repo
repo, then `ion repo fix`, each commit proven, and one pull request kept up to date with the score
before and after and the why of each commit; closed when nothing is left to propose. The catch:
a pull request opened with `GITHUB_TOKEN` does not start the repo's CI. Create a
[fine-grained token](https://github.com/settings/personal-access-tokens/new) on that repo only,
with *Contents*, *Pull requests* and *Workflows* set to read and write, and save it as the secret
`ION_REPO_BOT_TOKEN` (or use a GitHub App's token; `KILN_BOT_TOKEN` is still read). Without it, ion-repo-bot still runs, but
`GITHUB_TOKEN` may never push `.github/workflows/`: the commits that write there are left out and
named in the pull request, and the repo must allow it in *Settings*, *Actions*, *General*: "Allow
GitHub Actions to create and approve pull requests". `score.yml`, called `on: pull_request`, comments
on each pull request what it changes in the score (the rules it closes and opens); a fork's pull
request gets it in the run's summary only. In a generated repo: `ion repo set update_bot=weekly` (or
`monthly`).

## Local CI replay

For a repository whose GitHub CI does not run (quota exhausted, Actions disabled),
`ion repo ci <commit>` replays it on the workstation, from the same `ci.yml`:

- the commit is checked out into a detached worktree outside the repo (`~/.cache/ion-repo/ci/`),
  dependencies installed from lockfiles (`uv sync --locked`, `pnpm install --frozen-lockfile`);
- each job that calls an ion-repo workflow (`django`, `api-contract`, `charter`, `pnpm`,
  `security`) is replayed with its `with:` inputs against throwaway PostgreSQL and Redis
  (podman, free ports); a job written in the project is replayed if it only uses `run:` steps;
- the backend (pytest) runs alongside the rest; one log per job in `~/.cache/ion-repo/ci/logs/`,
  and each job's duration kept per repo in `~/.cache/ion-repo/ci/durations/`;
- the verdict is pushed as a git note (`refs/notes/ci`) to origin. Its first line,
  `kiln ci: success`, is what `scripts/ops/lib/green-ci.sh` accepts before a deployment; the note
  also lists **not replayed** jobs (services other than PostgreSQL and Redis, third-party
  workflows…). An un-replayed ion-repo workflow makes the verdict `failure`; a red `sbom`, which is
  informative, does not.

`--skip <job>` skips a job (noted in the verdict), `--no-push` keeps the note local, `--keep`
leaves the worktree for investigation. With `git config statusline.ci local`, the status line shows
this verdict for the integration branch. While `ion repo ci` runs in the repo, it prints its
progress after each step and at least once a minute (`NN % · ~MM min left` from previous
durations, parallel lanes counted by their longest, or steps done out of total on a first run),
`ion repo ci status` prints that same line for the running job (`.pid` file), and the status line
shows `CI 42%`, read from `~/.cache/ion-repo/ci/<repo>-<commit>.progress`, which it rewrites after
each step and removes at the end.
`ion repo ci` no longer runs on every merge into `develop`: only on a release's `release/vX.Y.Z`
branch (`/repo:release` skill), whose verdict covers the merge commit into `main` (same files).
Between releases, only fast linters run on changed files; GitHub CI (`ci.yml`) only triggers on
`release/**` branches.

## Claude Code plugins

ion-repo is also a [Claude Code](https://docs.claude.com/en/docs/claude-code) plugin marketplace; `ion repo install`, outside a repo, adds it and enables `ion-repo` for every session, or by hand:

```sh
claude plugin marketplace add antoine-tena/ion-repo
claude plugin install repo@ion-repo
```

| Plugin | What's inside |
|---|---|
| `repo` | Skills for the git workflow (`worktree` = a branch in its own worktree via `ion repo worktree`, `.env*` files copied, JavaScript dependencies installed and the main tree's mypy and ruff caches copied when the lockfile and tool config match (first `ion repo check` of annski: mypy 32 s, 3 s warm), `merge` = into `develop`, the branch's new duplicated code judged first (`ion repo clones`), and in a repo that ships a Claude Code plugin, the installed plugin updated after the push in the scopes where it is installed, then Claude Code to restart, `release`, `cleanup`, `review` = a branch's commits before they go public, and the whole repo before a release, `backlog`, `update` = self-update, `adopt` = bring an existing repo under ion-repo, `resize` = move a repo up or down ion-repo's sizes, what the new size brings or removes shown before the merge, `modernize` = the gaps of `ion repo score --roadmap` closed one at a time, tests first, each proven by `ion repo score --rule`), `tidy` (a whole repo's structure and names refactored, back, front or all, behavior unchanged: inventory, a plan you approve, one commit per group of moves, what is visible from outside left alone unless you accept it), `dedupe` (a whole repo's duplicates merged, of look, behavior and logic: inventory with `ion repo clones --all`, a plan you approve that says what will differ on screen, one commit per group), `split` (files and functions over the size limits cut by responsibility, behavior unchanged, on a plan you approve), `safeguard`, `prune`, `tighten` and `document` (the other four passes of a whole-repo refactor, in the order safeguard, prune, dedupe, split, tidy, tighten, document, none changing behavior, each on a plan you approve: `safeguard` pins what the code does today with tests on the main journeys, `prune` removes dead code, unused files, exports, dependencies and routes, scripts first with `ion repo fix --rule DEAD-CODE` and `UNUSED-DEPENDENCIES`, `tighten` raises lint, typing, error handling and constants beyond the Ion standard gaps that `modernize` closes, `document` brings the README, the repo map and the comments up to date, proven by an install from scratch; no screenshot comparison in any of them), `report` (an ion-repo defect met in your repo becomes an issue or a PR, posted once you approve), `contribution` (an outside contributor's PR handled like a well-run open-source project: untrusted code read before anything runs, triage, review, a merge that credits them, nothing posted without your yes), `upstream-pr` (the other way round: a ticket sent as a PR to the maintainer of the repo you forked, on a branch of their layout with only that subject's commits, a title and a body written for a reader who does not see the fork and follow their conventions, shown first, opened only on your yes), `good-first-issues` (a small, steady stock of `good first issue` issues drawn from your backlog and reserved for newcomers, refilled as they get merged), `token` (a service token pasted once into a git-ignored `.<service>/` folder, never shown), `prompt` (a clean prompt, ready to paste, for a Claude Code session, a subagent, a system prompt or another model: the goal and why, the context this session holds, constraints, when it is done, the output expected; for a Claude Code session, the whole `cd <repo> && claude --model sonnet --effort low --name "…" "…"` command, ready to paste, the effort chosen for the work (`high` only for money, concurrency or production data); for backlog tickets, the line `ion repo session` prints, several sessions grouped so that no two edit the same files, as every command that opens a session for the user is written), `skill` (a skill of an Ion tool's plugin written or sharpened, after Anthropic's skill-creator: by default a light path, the intent drawn from the conversation, the `SKILL.md` in the plugin of the right craft, one trigger case not run, the docs, no session started; only on request or for a skill that misfires, the test loop of `references/eval.md`, trigger cases and near misses plus behavior cases with `llm` graders in `plugins/<tool>/evals/`, run by the user alone through `ion repo eval-skills` or the same locked `claude plugin eval` line, the report read failure by failure, the description rewritten until the cases pass) and `detail` (the detail of the last debrief report, or of one line of its Done with `/repo:detail 2`), `pause` (the session's place kept before leaving it: its name, where it stopped, the next step, listed above the first prompt of the next session in any repo with `claude --resume <id>`, until resumed or its branch deleted, by `session_start.py` through `paused.py`), `boss` (orchestrator session that never codes and never spawns subagents: reads memory and backlogs, checks each pasted report against git, worktrees and closed tickets, blocks off-plan work, spots stale or duplicate tickets, and prints the next `claude` command; survives `/clear`), `color` (another color for your bar in the chat, picked from a palette, more on request or any color you name, written as a Claude Code custom theme; and for the gray bar of what came from elsewhere, in `~/.claude/chat-colors.json`, the theme having no key of its own for it; and your messages on the right, like a messenger app, by `"person_side": "right"` in the same file), `names` (the names the chat shows above the messages, yours, your Claude's and those of what came from elsewhere, by default your git name, `Claude` and each one's own name, written to `~/.claude/chat-names.json`), `statusline` (another look for the status line, its style and its palette, `chat` and the one-hue ones offered first, each previewed before it is chosen, a palette offered by its four colors and what each means rather than its name, set with `ion repo set`), `look` (the three at once, in one form where each is kept by default; asked at session start in any folder once, then only when it offers something new, whatever the answer, "never" closing it, by `session_start.py` through `look.py`); the `debrief` output style (`output-styles/debrief.md`, shown as `repo:debrief`), the style of the repos ion-repo generates (`"outputStyle": "repo:debrief"` in their `.claude/settings.json`), offered by `/output-style` everywhere else, never forced: the message that closes a piece of work opens with one bold sentence giving the result, then the git state in a few words (merged, or committed on the branch, not merged; routine steps only when unusual), then, each fact said once, **· Done** (only what adds to that sentence: a departure from the request, what was not done or not really run), **! Critical** (only what would change the user's answer, two short lines at most), **› To do** (the single next step one `ok` starts; long checks such as full test suites, `ion repo ci` and end-to-end belong to `/repo:release` alone, never a To do after a merge) and **× Blocked:** (only what Claude cannot do, its command in one `bash` block; work for a session in another repo given as the command that opens it with its prompt), a part with nothing in it left out, the word `detail` closing the report (`detail 2` for one line of Done), titles in the user's language, each line opening with its keyword, no diff nor file list; Claude writes freely when the format falls short, often for a long output; the skills that used to sum up in their own way (`merge`, `release`, `cleanup`, `review`, `update`, `adopt`, `/host:deploy` of ion-host) point to it; not forced, it leaves the style you chose in place: outside the generated repos your own `outputStyle` stays, and inside them `/output-style` writes your choice to `.claude/settings.local.json`, which wins over the repo's; hooks that guard protected branches and files (`pre_bash.py`, which runs `branch_guard.py` and `rtk.py` in one process, reading git config once: it judges a commit in the folder it runs in, after the command's `cd`, `pushd`, `git -C` or branch switch, and refuses bulk staging there, `git add -A`, `--all` or `.`, `git commit -a` or `--all`, the files to be named instead, `git add -p` and `git add -u <path>` allowed (`bulk_staging.py`, the command cut into subcommands outside quotes and heredocs by `shell_parts.py`), and `protect_files.py`), refuse a `Claude-Session:` line in a commit message, and a `Co-Authored-By: Claude` on a machine set to `ai_trailers=never`, draw a colored bar beside each chat message (`chat.tsx`, a Claude Code mod: blue for the person, Claude's color for Claude, each under its name (`/repo:names`) with the time on the right, `HH:MM`, or `2 nov. 21:11` another day, the time the message was first drawn since Claude Code gives mods no message time, so a resumed session shows its resume time on old messages, gray with its own name for another session or a task, a name `/repo:names` and a color `/repo:color` change, theme colors so `/theme` changes them; a debrief report made to be scanned, the result on a green banner, each part's title in a pill of its color with bullets to match, inline code apart; your messages on the right when `person_side` is `right` in `~/.claude/chat-colors.json`, bar on the right and each line pushed right, Claude's and the gray ones staying left), check each edited file (`check_file.py`, which leaves unused and undefined names to the commit: between two edits of one change they are false), create and remove Claude Code's own worktrees (`claude --worktree`, `EnterWorktree`, isolated subagents) the way `ion repo worktree` does (`worktree_create.py`: an existing one entered again, the files of a `.worktreeinclude` copied, dependencies installed only in a repo ion-repo looks after, a failed preparation never costing the worktree; `worktree_remove.py`: its dev servers stopped, its branch deleted only if merged, a locked worktree kept; a subagent's worktree stays after it, `/repo:cleanup` removes it), tell Claude before it stops what the session added to the files it edited (`stop_check.py`, in Claude Code only, in a repo with a `charter.toml`: before the first Edit or Write of a file its content is kept in `~/.local/state/ion-repo/stop/<session id>/`, and at `Stop` `charter introduced` measures the bans and ratchets on each changed file, before and now, so a finding the file already had is never said; a finding is said once per session and nothing is said while Claude is already going on because of a Stop hook, so it cannot loop; a file written by a shell command is left to the commit; the grid is not checked yet; `ion repo set stop_check=bans|off` narrows or turns it off; with no `charter`, a broken charter or a check over 20 seconds Claude stops as usual. Cost, measured on a generated Django repo on a 16-core machine loaded at 50: about 160 ms of CPU for an edit or a stop with nothing changed, about twice a bare `python3` start, and about 1 s of CPU, 2 s of wall time, for a stop with 1 to 5 changed files; nothing is run when no file changed since the last check), keep the session's place across a compaction (`compact_place.py`, Claude Code only: before it, the worktree, branch, ticket, uncommitted files, last commits, unfinished tasks, last request and last words are read from git and the transcript, and right after it they are handed back to Claude, once; it is not a paused session, nothing is listed elsewhere), tell Claude when the 5-hour usage window is nearly over (`usage_pause.py`, Claude Code only, after a tool call or at a prompt: at 90 %, or sooner when the pace of the last minutes reaches the limit within 15 minutes and before the reset, once per window, it says to finish the step, commit and keep the place with `/repo:pause`; the figures come from the status line below, which leaves them in `~/.local/state/ion-repo/usage/`, so without it nothing is said), and ask at session start (`session_start.py`, with ion-repo's logo and what's new above the first prompt, `first_prompt.py`; a session started outside any repo, in `~` or `~/code`, gives Claude the repos below it, and Claude says in one line, with the command that restarts there, when a task belongs to one of them, since a repo's `.claude/settings.json` (its plugins, permissions and env) loads only from the launch folder, `place.py`; another session still running and at work on the same repo in the last ten minutes, worktrees included, is told to Claude at start and resume, naming those in the same worktree explicitly so Claude opens its own before editing, and otherwise goes on in its own worktree, asking only when it needs one of those branches, `others.py`; a worktree another live session works in is refused to `EnterWorktree`, and one of its own from that branch proposed, `worktree_enter.py` (a `cd` into it is not guarded); before writing a prompt that starts work, `/repo:prompt` lists the sessions open on the repo (`others.py`) and the worktrees, and asks when one already covers it; after an update, Claude is told once what rules were added or changed from the release notes and the grid's `since`, in three lines at most; the repo's cached score in one line above the first prompt and in the status line, asked again in the background when older than fifteen minutes and after an edit, once a minute at most and only in a repo ion-repo looks after (`score_cache.py`); a red integration branch is told to Claude, a run GitHub never started apart from a failure of the code; the start does not wait for GitHub: it says the verdict kept at an earlier start, an hour old at most, and asks again in a detached process for the next one, so the first start in a while may say nothing): one question for every update waiting, "Update everything" or "Not now", carried out in order: the ion-repo tool (`/repo:update tool`, in ion-repo repos), the other Ion tools behind their source in any folder (`ion outdated` of `ion`: a tool from GitHub behind its `develop`, one from PyPI behind its latest release, never one installed `--editable`; ion-repo among them outside its repos) by `ion upgrade`, then the repo (`/repo:update repo`, which lays their pieces too), and a restart of Claude Code, each at the pace of an ion-repo update (`ion_tools.py`), adoption in your other repos ("Yes", "Later", "Never for this repo"), all paced by one goodwill score that each yes raises and each no lowers (`reminders.py`); `git config ion-repo.update-check false` turns the questions off; the context7 MCP server; a shared status line in four styles, redrawn every 5 seconds (`refreshInterval`; `ion repo install` sets it in `~/.claude/settings.json`; `plugins/repo/scripts/statusline.py`, in English, in ion-repo's colors) (`ion repo set statusline=plain|band|classic|classic-band`, or `none` to remove it, or `custom` to keep your own, chosen by itself when you already have one), in twenty-nine palettes (`ion repo set statusline_palette=…`, eight of a single hue, `blue`, `pink`…, a gray then the hue from the least to the most striking, `chat` the person's and Claude's colors of the chat, after the theme and `/repo:color`), dark or light after Claude Code's `/theme` that shows the session's id (the one `claude --resume` takes) and the context in tokens, its colour rising with what each message costs, in red once the prompt cache has expired (the next message writes it all again); condensed command output with [rtk](https://github.com/rtk-ai/rtk) (`rtk.py`, when rtk is installed, `mise use -g github:rtk-ai/rtk`, without `rtk init` since the hook ships here; Claude Code only, and not in auto and plan modes, where a rewritten command would get no verdict from the auto mode classifier and not run). Codex and agy run the same Python hooks when the plugin is installed in them (`agent_io.py` reads each one's format and answers in it): in both, the commit and file guards refuse and the edited files are checked (every file of a Codex `apply_patch`), and the session start context arrives; rtk stays silent there, since a rewritten command escapes Codex's rules (one forbidding `git log` let `rtk git log` through); the chat bar (`chat.tsx`) is Claude Code's. |
| `debrief` | The `debrief` output style of `repo` alone, picked with `/output-style` (`debrief:debrief`), without its skills, hooks or status line: for a machine that wants the end-of-work report and keeps its own git habits (`claude plugin install debrief@ion-repo`). |
| `kiln` | The `repo` plugin under its old name, kept for the machines still moving from kiln (the update command of kiln 0.4.10 installs `kiln@kiln`); `ion repo install --machine` replaces it by `repo@ion-repo`. Install `repo`. |
| `django` | Skills `migration`, `regen-api` (API types regenerated) and `postgres-read` (read-only PostgreSQL MCP). |
| `nuxt` | Skills `nuxt`, `vue-best-practices`, `vue-testing-best-practices`, `vitest` and `preview` (screenshots on three phones and a desktop, or `--sweep` across routes and sizes up to 4K listing overflows, overflowing elements and console errors, no MCP needed); `polish` only forwards to `/design:polish` of ion-design, where the visual audit of a page now lives. |
| `playwright` | The Playwright MCP server, in its own plugin because it starts node and a Chromium (about 1.5 GB) for the whole session: generated Nuxt repos list `"playwright@ion-repo": false`; turn it on with `"playwright@ion-repo": true` in `.claude/settings.local.json`. |
| `stripe` | Stripe MCP in test mode. |
| `serena` | Read-only [Serena](https://github.com/oraios/serena) MCP for symbol navigation in big repos. |

A repo that deploys to a server of its own (`deploy=vps`) gets `host@ion-host` instead, from the catalogue of ion-host, the family's hosting tool (`antoine-tena/ion-host`): skills `/host:deploy`, `/host:prod-logs` (read-only diagnosis) and `/host:prod-dump` (production copied into a throwaway database). The `vps` plugin they came from is gone: `ion repo update` enables `host@ion-host` in place of `vps@ion-repo` and rewrites `/vps:deploy` and its siblings where the project cites them.

Generated repos enable the right plugins for their stack automatically.

## VS Code extension

`editors/vscode/` (not published yet): the score in the status bar and each finding of
`ion repo score --json` on its line, with its why, its source and, when a script fixes it, a quick
fix that runs `ion repo fix --rule <ID>`. No rule of its own. Settings: `ionRepo.executable` (the
command to run, a machine setting: a repo cannot change it), `ionRepo.runOnSave`,
`ionRepo.sarifPath` (a SARIF file merged with the findings).

## Pieces of other Ion tools

A craft's know-how lives in its own tool (ion-host for the server, ion-secure for credentials…),
not in ion-repo; a generated repo still needs that tool's skills and files. Decided on
2 November 2026 (ion-repo#T-394), for ion-host, ion-secure, ion-maintain and every later tool:
**a tool ships its piece of a project the way ion-repo ships its own, as a Copier-format template
in the tool's repo, and `ion repo update` updates every piece with the same engine.**

- **Skills**: from the tool's own catalogue, never from ion-repo's. The generated
  `.claude/settings.json` adds the tool's repo as a marketplace, at its default branch since a
  tool's `main` has no catalogue or its old one, and enables its plugin under the condition that
  brings its piece: `deploy=vps` gives `host@ion-host`, a website or an app (`frontend` nuxt,
  next, astro, vite-react or tauri) `design@ion-design`, in the studio's repos (`owner`, those
  tools being private) `words@ion-words` and `media@ion-media`, and in `emberstudio-fr` sites
  `deal@ion-deal`. A repo that keeps its own settings file
  (`kept`) gets those plugins from `ion repo update` too: only additions, its own entries stay.
- **Files**: the tool's repo holds a `copier.yml` at its root (`_subdirectory: piece`,
  `_answers_file: .copier-answers.<tool>.yml`) and the `piece/` folder. `ion repo new` renders
  each piece after the template, `ion repo update` updates each one after it, a three-way merge
  with inline conflicts like the template's; frozen and kept files are spared the same way.
- **Answers**: `.copier-answers.yml` stays the one source. ion-repo passes all of its answers to
  each piece (a piece reads `title`, `vps_host`… without asking them); a piece's answers file only
  records its revision and the questions of its own. A piece reads these answers without
  declaring them: a `when: false` question is hidden, and Copier's update renders the new revision
  without it (`{{ name }}-heal.timer` rendered `-heal.timer`, the project's one deleted). At a
  terminal, `ion repo new` asks the questions of each piece it brings after its own (`--defaults`
  and no terminal take defaults; `--data <tool>.<question>=…` answers them without asking).
  `ion repo set <tool>.<question>=<value>` writes the answer into `.copier-answers.<tool>.yml` and
  reruns that piece's update, validated by the piece's own `validator` (a refused value leaves the
  file as it was). `ion repo update` keeps the answers set; a new question of the piece takes its
  default and is named in the update's note. Each piece follows its tool's releases (the latest tag,
  candidates on the `beta` or `edge` channel), its revision apart from ion-repo's.
- **On the server**: what a tool installs on a server (systemd units, scripts run as root) is
  still rendered in the repo, reviewed and committed; the tool's command carries it there at
  deployment. Nothing lives only on the server.
- **One table**: which tool brings a piece, its catalogue, its plugin, its template's repo and
  the condition, are written once in ion-repo (`pieces` in `copier.yml`), read by the settings and
  by `ion repo new` and `ion repo update`; a tool with no template yet (ion-host while its repo is
  private) brings its plugin only.
- **A piece that leaves ion-repo for its tool**: the tool's first release renders the moved files
  byte for byte as ion-repo's last did; improvements come in its next releases. Copier deletes a
  file the template dropped, even one the project changed, so the ion-repo release that drops
  them ships a conversion: `ion repo update` puts the moved files back as the project had them,
  lays the tool's piece without overwriting a file, and writes its answers file; the tool's next
  release then merges in three ways. A moved skill keeps its forward, and the update rewrites its
  old name where the project cites it (as `/vps:deploy` became `/host:deploy`).
- **Private tools**: the Ion tools' repos are private today. ion-repo, public, names a tool's repo
  only in the repos that use its piece; a machine that cannot fetch it gets a note (the repo out
  of reach, and `gh auth login`, `gh auth setup-git` with an account that reads it) and the rest
  of the update, the piece's files left as they are; git never asks for a password there. A piece's files leave ion-repo's template
  only once its tool's repo is public, so that `deploy=vps` keeps working for everyone; a skill
  may go earlier, a missing skill breaks no file.
- **ion-render**: nothing new in kind. A piece is one more request of its contract (template,
  revision, answers, destination); it needs the answers file's name as an input, answers passed
  without being recorded, and its adopt mode to lay a piece without overwriting.

Turned down: ion-repo carrying the tools' files in its own template (the craft would stay in
ion-repo, a private tool's content would land in a public template, each fix would wait for an
ion-repo release); and each tool writing its files with a command of its own (`ion host render`:
a second update engine per tool, without the three-way merge, the conflicts, the frozen files or
ion-render, and a second place for the project's settings).
Proven on a copy (ion-repo-sandbox): ion-host's `heal` piece (`config/vps/heal.sh` and its
systemd units) moved out of a copy of ion-repo's template into a copy of ion-host; a project
generated before the move, its `heal.sh` changed by hand, came through the handover with that
change and its answers file, then took ion-host's next release merged with it. Replayed with the
code `ion repo update` runs (ion-repo#T-418, `pieces.py`, `pieces-T-418/`), plus a machine without access to ion-host's
private repo: a note, the tree untouched.

## Evolving the template

Edit `template/` on a branch, then merge it into `develop`: projects receive it on the next
release through `ion repo update` (the session-start hook offers it). To try an unpublished
template: `ION_REPO_TEMPLATE=~/code/kiln ion repo new …`.

From a project, an ion-repo defect is reported here (`[REPORT-TO-ION-REPO]` in the generated
charter), through the `repo:report` skill:

- **pull request** against `develop` when the fix is clear and local, from a fork: ion-repo
  belongs only to antoine-tena, the only one who writes and merges there;
- **issue** when a choice has to be made between several paths, or when you do not know how to fix
  it. When in doubt, open an issue first: a PR on an unsettled choice risks being redone.

The skill checks first that ion-repo is up to date and that nobody has reported it yet, writes in
English with nothing private from the project, and only posts with the user's explicit consent: it
is public, under their GitHub account.

In `template/`, only `.jinja` files are rendered; a folder `{% if … %}name{% endif %}` only exists
when the condition holds; questions live in [`copier.yml`](../copier.yml) and shared macros
(Python strings formatted for ruff) live in [`macros.jinja`](../macros.jinja).

```sh
uv run pytest            # every stack renders to valid files
uv run ruff check . && uv run mypy src tests
```

## Charter engine

`src/ion_repo/charter/` reads `charter.toml` at the repo root. Bans (`[bans]`: `django-signals`,
`logging`, `django-migrations`, `constant-time`, `personal-data`, `vue-style`,
`audit-references`, `forbidden-files`, `identical-copies`, `compose-profiles`, `adblock-names`
(`[ADBLOCK-NAMES]`: `id`, class or anchor hidden by ad blockers), `forbidden-tools`: never pip nor
docker, nor their files, `stack-versions` `[VERSIONS]`: one version per component (Python, Node.js,
PostgreSQL, Redis), the same across Containerfiles, compose, CI, `.nvmrc`, `.python-version`,
`engines` and the table in `docs/versions.md`, replayed before each commit by `charter versions`),
ratchets and floors (`[ratchets]`, `[floors]`: `file-size`, `instructions-size` `[CONTEXT-SIZE]`: a
`CLAUDE.md` of at most 10,000 bytes, `long-routes`, `django-locks`, `occurrences`, `test-density`,
`constant-names`, `constant-units`, `constant-homonyms`), `[types]` (mypy as a ratchet) and
`[coverage]` (pytest-cov floors); parameters live in each rule's docstring. Repo-specific rule: a
module listed in `local_rules`, with `check(repo, params) -> list[str]`. The list of unverified
rules (`scripts/ci/unverified-rules.txt`) is recomputed by ion-repo on every `set` and `update`.

Waivers: `waivers.toml` at the repo root (never rewritten by ion-repo) waives a rule for the whole
repo or specific paths (`[[waiver]]`: `rule`, `paths`, `reason`, `by`, `since`, `until`,
`renewals`). At most one week the first time, then one month, three months, six months on each
renewal; `until = "never"` for a permanent waiver, always displayed. `charter` lists active
waivers, warns in the second half of the period, and fails on an expired or malformed waiver, one
that no longer matches anything, or one on a non-waivable rule (`PERSONAL-DATA`, `SECRETS`,
`NO-COMMIT-ON-MAIN`, `LOCKED-DEPENDENCIES`). A waiver with `file = "…"` (instead of `rule`) freezes
a generated file: `ion repo update` and `ion repo set` leave it alone, and `ion repo update` shows
what ion-repo changed there between the two versions, to apply by hand or pick up by removing the
waiver.

```toml
[[waiver]]
rule = "FILE-SIZE"
paths = ["backend/app/import_x/*.py"]
reason = "module copied as-is from project X, split planned in acme-shop#T-31"
by = "antoine"
since = 2026-10-16
until = 2026-10-23
```

## Releases

ion-repo is used daily on a handful of real repos, including one in production. It is young, so it
numbers releases like Claude Code does: in `0.x`, every release bumps the patch, breaking changes
included (`0.4.1 → 0.4.2`), listed first in the release notes and migrated by `ion repo update`; the
minor only moves for a milestone. Strict semver starts at 1.0. Each release is first a candidate
(`v0.4.2-rc.1`) used on the author's own repos; it is promoted to `main` (`v0.4.2`) only once
it has soaked (24 hours since its tag and at least one repo updated to it; 2 hours, no repo
required, for a candidate of fixes only), its CI green (macOS and end-to-end tests included) and its update
rehearsed on a copy of each repo, so a release never needs an emergency fix. A promoted release
reaches the tool through git from GitHub (`uv tool install git+https://github.com/antoine-tena/ion-repo@vX.Y.Z`; the `pypi` workflow only makes its GitHub Release; neither PyPI nor the Homebrew tap carries it, ion-repo#T-482). `kiln-cli` and `keramos-kiln` had their last release at v0.4.11:
at its first run as a uv tool each installs `ion-sh` and `ion-repo`, removes itself and moves the Claude
Code catalogue; a failure leaves it working and prints the command that finishes. Projects are generated and updated from the latest release, pin ion-repo's workflows to
that exact tag, and `ion repo update` shows what changed in each release it applies (see
[`CHANGELOG.md`](../CHANGELOG.md)).
Work is integrated in `develop`; `main` only receives releases; `ion repo version --minor` moves
the minor at a milestone.

- **Candidate** (`v0.4.2-rc.1`): cut from `develop` on a branch `release/v0.4.2`, with its entry at
  the top of [`CHANGELOG.md`](../CHANGELOG.md). Only machines on the `beta` channel follow it
  (`ion repo set channel=beta`), open to anyone. The `edge` channel, for ion-repo's own development, reads the
  checkout live (see [Commands](#commands)).
- **Promotion** (`v0.4.2`): the same commit is tagged and merged into `main`. `ion repo version`
  shows the candidates, their age, who adopted them, which are ready and the next number.
- **Users** update at every release, patches included: the session start hook offers the tool,
  then the repo; `ion repo update` applies the release, shows what is new and moves forward the
  release (SHA and tag) at which the repo's `ci.yml` cites ion-repo's workflows.
- **The tool**: `ion repo status` says which release each repo comes from (`v0.4.0 → v0.4.2`), the
  banner which one the tool is (`v0.4.2 +3 · abc1234`: three commits after v0.4.2, installed from
  a folder). Only a release updates a repo: a tool that is not one (a folder ahead of its tag or
  modified, a branch) is refused by `ion repo update`, `ion repo new` and `ion repo adopt`, which
  give the command installing the release. To try ion-repo's code on a throwaway repo:
  `ION_REPO_TEMPLATE=<ion-repo's folder>`.

Linux, WSL and macOS are supported.

<p align="center">
  <img src="assets/ion-repo-update.svg" alt="ion repo update: a framed list of what is new in each release crossed, read from ion-repo's changelog" width="680">
</p>
<p align="center"><i>What <code>ion repo update</code> shows as it crosses a release, read from ion-repo's changelog.</i></p>
