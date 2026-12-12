# ion-repo reference

> **kiln is now ion-repo** (31 October 2026), the repo tool of the Ion family: the command is `ion-repo`, typed `ion repo …`; the package `ion-repo` on PyPI; the Claude Code plugin `repo` (skills `/repo:merge`…) in the `ion-repo` catalogue. The `kiln` command is gone since v0.4.13; the last `kiln-cli` (v0.4.11) moves a late tester to `ion-repo` at its first run. `ion repo update` moves a project's old names: rules in `.claude/rules/ion-repo/`, skills `/repo:…`, `[REPORT-TO-ION-REPO]`, variables `ION_REPO_…` (`KILN_…` still read), plugins `repo@ion-repo`, waivers in `waivers.toml` (`git mv` of `kiln-waivers.toml`, still read while alone; both present is an error of `charter`); `ion repo install --machine` moves the machine's kiln catalogue to `ion-repo`.

Everything ion-repo offers, at the release it is: every command and option, every setting, the
reusable workflows and the Claude Code plugins. The [README](../README.md) shows what ion-repo is
for; this page is what you look things up in. `tests/test_docs.py` fails when a command,
option, setting, plugin, skill, hook or workflow is missing here.

*English · [Français](reference.fr.md)*

- [Commands](#commands)
- [Settings](#settings)
- [What a generated repo holds](#what-a-generated-repo-holds)
- [Reusable GitHub workflows](#reusable-github-workflows)
- [Claude Code plugins](#claude-code-plugins)
- [Pieces of other Ion tools](#pieces-of-other-ion-tools)
- [Releases](#releases)

## Commands

<p align="center">
  <img src="assets/kiln-home.svg" alt="kiln's welcome screen: a pixel-art ion-repo above its commands, grouped by project, day to day, the grid and all repos" width="620">
</p>
<p align="center"><i><code>ion-repo</code> on its own: every command, grouped by what you are doing.</i></p>

`ion-repo <command> --help` (or `-h`) draws a command's options the same way: the banner, a short usage line (`ion repo new [options] [directory]`), its arguments and options. `ion-repo --version` (or `-V`, `-v`) prints the version.

| Command | What it does |
|---|---|
| `ion repo new [dir]` | Questionnaire, generation, the other Ion tools' pieces its answers bring ([Pieces of other Ion tools](#pieces-of-other-ion-tools)), lockfiles, install, first commit on `main`, then `develop` where all work happens. Three questions (what you build, size, language), the rest by option: `--name`, `--title`, `--description`, `--type`, `--size`, `--backend`, `--frontend`, `--language`, `--owner`, `--team`, `--podman`, `--vps`, `--goal`, `--prod-url`; `--no-github` (local only), `--no-install`, `--template` (another source), `--all-questions` (the whole questionnaire). `--fleet` makes one repo for many Astro sites ([Fleet of sites](#fleet-of-sites)). |
| `ion repo adopt` | Bring an existing repo that ion-repo did not generate to the level of `ion repo new` (`--template` for another source), on a work branch (`chore/ion-repo-adopt`, opened by ion-repo when run on `main`, `master` or `develop`): the template rendered with what ion-repo finds in the repo (the stack, from the marker files of `backend/` and `frontend/`, or of the root when the code lives there: a Vite app or a `manage.py` at the root, recorded as `frontend_dir = "."` or `backend_dir = "."` in the answers, which CI, hooks, rules, charter, Dependabot, `ion repo check` and `ion repo dev` follow; the size via `--size`; the owner, from the `origin` remote) and every file the repo lacks laid: `CLAUDE.md`, `.claude/rules/ion-repo/`, the size's `charter.toml`, pre-commit hooks, the CI calling ion-repo's workflows, `docs/backlog/`. Never overwrites a file: those the repo has, and its code folders, are recorded under `kept` in `.copier-answers.yml`, which `ion repo update` never writes either; the `.gitignore` gets the template's missing lines. Then the existing debt the charter finds. From then on `ion repo update` replays the template like in a generated repo; a repo adopted before 0.4.6 is completed by `ion repo adopt` again. |
| `ion repo publish` | Create the private GitHub repo and protect its branches, for a project generated without `gh`. On a repo already on GitHub (an adopted one), make `develop` from `main` where it is missing, make it the default branch, add the `main` and `develop` rulesets it lacks and turn on Dependabot's security fixes. |
| `ion repo install` | Set up a machine after a clone: tools, dependencies (`cargo fetch` for a Tauri app, which names WebKitGTK's packages on Linux and WSL when they are missing), `.env`, migrations, pre-commit. Outside a repo, or with `--machine`, ion-repo for the whole machine: the `ion-repo` command as a uv tool, the plugin catalogue and the `ion-repo` plugin at user scope (every Claude session), the machine's settings. Re-runnable: only what is missing is done. |
| `ion repo dev` | Run the project on the machine, in the background. The code you edit runs there, reloaded at each change: the stack's servers and the processes a folder's `Procfile.dev` lists (`worker: uv run celery -A core worker`, in foreman's format). A folder the stack does not serve, such as an adopted repo with Vite and Express at its root, runs the `dev`, `dev:*`, `server`, `serve` and `watch` scripts of its `package.json` (`start` when there is none of them), with the package manager its lock names, its dependencies installed first when `node_modules/` is missing or older than the lock. The stack's front goes through its lock's manager too: an adopted Nuxt app kept on npm runs `npm run dev`, not `pnpm dev`. What you never edit runs in podman: the `db`, `postgres` and `redis` services of the compose file, restarted with their data and waited for (health check) when a process outside the front needs them. A server whose port another process already holds (another project's `ion repo dev`) runs on the next free one, told by its command or its environment (`runserver 8001`, `--port`, `NUXT_PORT`), and named with its real URL; the other processes follow it: a value of their environment naming the old port names the new one, and the front gets the backend's real address (`NUXT_BACKEND_URL`, `BACKEND_URL`, `API_URL`, and a variable its config reads with a default on the old port, such as `NUXT_PUBLIC_API_BASE`). A server is taken as ready once its own process listens on its port, never another one answering there. A server that cannot be told its port (a `Procfile.dev` line) is not started: ion-repo names the process holding it, or the worktree whose `ion repo dev` holds it. A small project runs everything at once; from three processes on, ion-repo asks what to run (everything, as last time, the front alone, or one by one; the front alone reads its folder's `.env` and not its `.env.dev`, the full local stack's overrides, so it can run on a remote API), and `--only django,nuxt` answers without asking. Once each server answers, ion-repo shows where to open it and offers to follow the logs (Ctrl+C leaves them, the servers keep running). Then `ion repo dev status`, `ion repo dev logs [service]` (`-f`, `--follow`, to keep reading) and `ion repo dev stop`, databases included unless another worktree of the repo still runs on them; `ion repo dev` again shows what runs. `--foreground` keeps it in the terminal, output interleaved and prefixed by process in colour (`django │ …`), until Ctrl+C. `--containers` runs the whole stack in podman instead, as in production. In a repo ion-repo's stack does not serve, whose compose file runs the project's own services while ion-repo would run its `package.json` scripts, the terminal offers the compose services in podman or the scripts on the machine, the last answer kept as the default; outside a terminal the scripts run and the compose file is pointed to. Outside a terminal (a script, a Claude session), nothing is asked. |
| `ion repo check` | Ruff and mypy for each Python project, ESLint and type checks for the front, rustfmt and Clippy for a Tauri app's Rust core, then `charter`; the test suites (pytest, Maven tests, `cargo test`) only with `--tests`, the release runs them all (`ion repo ci`). Only what the branch changed, unless `--all` or on a `release/` or `hotfix/` branch, which starts level with the integration branch. With `--tests`, pytest runs only the tests that change reaches, one line telling which and why: the tests of each Python package (the top-level folder, under `src/` in a src layout) holding a changed file, a changed test file by itself, and the packages whose test files import a changed module directly (the imports are read, not followed); a changed `conftest.py`, `pytest.ini`, `pyproject.toml`, lockfile or Python file at the root of the project, the settings, or a shared `core/`, `common/` or `shared/` package runs the whole suite, as `--all` does, and none is run when only files outside any tested package changed. The suites of the front, Maven and `cargo test` are not narrowed. The databases of the compose file are no longer started when `ci.yml` has a Django job: each run uses its own throwaway PostgreSQL and Redis, so two worktrees checking at once never share a database. Typing goes through `charter types` when the charter declares `[types]`; a Django backend's tests run on the throwaway PostgreSQL and Redis of the Django job of `ci.yml`, with its variables, as `ion repo ci` replays them. Missing or outdated `node_modules` are installed from the lockfile first, a venv moved with its repo reinstalled. A front's scripts run through the package manager that wrote its lock (`npm run lint` in an adopted npm repo, which pnpm would install over); a check the repo has no means for (a `lint` or `typecheck` script its `package.json` lacks, mypy neither its venv nor its `pyproject.toml` has) is named and skipped, not failed. Each check prints its time and a total. A full run with `--tests` (`--all`, or a `release/` branch) appends to the repo's test ledger, if the repo has `docs/exploitation/test-ledger.md`, the duration of each check, the 30 slowest tests (pytest `--durations`) and the tests that failed then passed on retry. A test marked `@pytest.mark.quarantine(until="YYYY-MM-DD")` is a known flaky one: the check fails once that date is past, or when it is more than 14 days away, so a quarantine never becomes permanent. In a fleet, the sites the branch changed are each checked ([Fleet of sites](#fleet-of-sites)); `--site <slug>` checks one alone, `--site <slug> --json` printing its report and nothing else. |
| `ion repo preview --site <slug>` | In a fleet repo (or one of its worktrees): builds the site as `pnpm build <slug>` does, then uploads it as a preview version of its Worker, never to production ([Fleet of sites](#fleet-of-sites)); `--json` prints `{"slug": …, "address": …}` alone. |
| `ion repo clones [--base REF]` | The duplicated code the branch brought, one line each: the copy, then the original to reuse (`file:lines ← file:lines`), `(renamed)` when only its names changed, `(similar)` for a function of a like structure written apart (jscpd `--similarity`, functions of fewer than 80 syntax nodes left out: those already reduced to one shared call match by their shape alone). jscpd (MIT, Rust engine, run by `uvx`, pinned) scans the whole repo in a few seconds without Claude and compares it with the commit where the branch left the integration branch (`--base`: another ref), so only new clones show. Lockfiles, `migrations/` and JSON files are left out; a repo's `.jscpd.json` adds its own `ignore` patterns. A report, never a failure: `/repo:merge` runs it after the linters and Claude judges each clone (reuse the original, adapt it, or keep the copy). |
| `ion repo set [key=value…]` | Show or change the repo's settings (see [Settings](#settings)); the repo is re-rendered. Outside a repo, or with `--global`, this machine's settings (`system`, `owner`, `team`, `code_dir`, `channel`, `statusline`, `statusline_palette` = the status line's colors: `stone-fire`, one hue each from the least to the most striking (on a dark terminal, dim to brightest) `red`, `orange`, `yellow`, `green`, `teal`, `blue`, `violet`, `pink` (`rose` of before 0.4.14 read as `pink`), `solarized`, `nord`, `dracula`, `gruvbox`, `catppuccin`, `tokyo-night`, `forest`, `mono`, `one-dark`, `monokai`, `everforest`, `kanagawa`, `rose-pine`, `github-dark`, `ayu`, `material`, `slate`, `zenburn` (`stone-fire` by default), offered at the first `ion repo install` by their colors (all well, to watch, to handle, urgent; `--levels` of the script, `--preview` draws a style for a sample session, `--help` lists its options), each dark or light after Claude Code's theme (`/theme`), with color-blind safe levels (blue, orange, vermilion) under its `-daltonized` themes, `ai_trailers` = whether Claude's commits and pull requests say Claude helped: `disclose`, the default and the answer to "choose for me" at the first `ion repo install`, or `never`, which empties Claude Code's `attribution` and makes the branch guard refuse a `Co-Authored-By: Claude`; `frozen_repos` = the repos of the code folder, by their path in it, that `ion repo update --all` leaves as they are, such as a witness repo kept at an old release on purpose); a key that only the machine has (`statusline`, `statusline_palette`, `channel`, `system`, `code_dir`, `ai_trailers`, `frozen_repos`) goes there from a repo too; kept in `~/.config/ion-repo/config.toml`, moved there from `~/.config/kiln/` at the first read. |
| `ion repo waive [RULE\|file]` | Waive an ion-repo rule (`--paths`, `--reason`), or freeze a generated file so `ion repo update` leaves it alone; `--renew` moves to the next tier (a week, a month, three months, six months) and keeps the waived paths unless `--paths` picks the entry; `--permanent` for a waiver with no deadline, `--upstream` to link the issue or PR opened on ion-repo. No argument: list the waivers. |
| `ion repo update` | Move to the latest ion-repo release (with a box listing what's new in each release crossed), compatible dependency upgrades, then checks. `--major`, `--no-template`, `--no-deps`. On the front, `typescript` stays on 6 (typescript-eslint and vue-tsc cannot run TypeScript 7) and `@types/node` on the major of `.nvmrc`, `--major` included. Run on `main`, `master` or `develop` with a clean tree, it opens its work branch itself (`chore/ion-repo-update`, dated when that one exists). `--rehearse` plays it on a throwaway clone first and only reports, the repo untouched. After the template, each piece of another Ion tool its answers bring is laid or updated (three-way, conflicts inline; a piece out of reach gets a note, its files untouched). After the template (and on every run, `--no-template` included), `ion repo fix`'s converters close what it leaves to the repo (actions and ion-repo's workflows pinned by SHA, digests), uncommitted like the rest; ion-repo's workflows pinned by SHA follow the next release without a conflict, then are pinned again. In an adopted repo (`ion repo adopt`), only what belongs to ion-repo moves: its names of 0.3 first (`charte.toml` → `charter.toml` with the repo's rule identifiers kept, the `charte` command of its hooks, the workflows `charte.yml`, `contrat-api.yml`, `securite.yml` and their inputs; the files whose own text still cites them are listed; a `docs/a-faire/` becomes ion-repo's `docs/backlog/`, `AF-NN` tickets turned `T-NN` with the same numbers), then the references to ion-repo's workflows, to the latest public release (ion-repo's `develop` on the `beta` channel), their inputs checked. Only a release of ion-repo updates a repo: a tool built from a checkout is refused, with the command that installs the release. A conflict the template leaves (marked `<<<<<<< before updating`) stops it right after the template, named, before the dependencies: resolve it, commit, then `ion repo update --no-template`, which runs the converters and the dependencies. |
| `ion repo tickets [PATH…]` | Write the repo's ticket IDs as `<repo>#T-NN` in `docs/backlog/` and `CLAUDE.md` (plus `PATH`s): shows the plan and what it leaves alone, writes on a yes, a second run changes nothing. `--dry-run`, `--yes`. `ion repo update` offers it. |
| `ion repo update --all` | Update every ion-repo repo in your code folder, one worktree each, merged only if checks pass (the checks run once the update is whole: a repo with nothing to take gets no branch, a template conflict is reported as such, to resolve in its worktree; a repo of `frozen_repos` is left as it is): one line per repo (✓ or ✗, the outcome, the duration), each repo's full output in a log under `~/.cache/ion-repo/update-all/`, named for a repo left to finish by hand; `--verbose` shows it all as it runs. `--all --rehearse`: each update on a clone, nothing touched, a summary per repo. |
| `ion repo status` | Branch, clean tree, template release (`v0.4.0 → v0.4.2` when behind), waivers, stack — for every ion-repo repo, then the most waived rules across them. |
| `ion repo version` | In ion-repo's own repo: latest public release, candidates (age, adopting repos, ready to promote), the number the next release should take and the planned tickets still open. `--minor` when the next one is a milestone. `ion repo version cut` cuts the release branch with a drafted changelog entry, then (once the entry is rewritten) runs the checks, waits for GitHub's CI and tags `-rc.N` only on green; `ion repo version promote` tags the ready candidate (green CI; `--urgent` skips the soak and the adopting repo), merges it into `main` and `develop`, and PyPI and the GitHub Release follow. |
| `ion repo grid [RULE-ID]` | The grid, held by ion-score, the Ion family's rules engine, which ion-repo depends on (the same commands as `ion score grid`, `ion score grade` and `ion score fix`): the practices ion-repo holds as the best today, one small TOML file per rule, each with its why, its sources (checked and dated), its level (adopt, trial, assess, hold) and how it is detected and fixed. `--theme`, `--scope`, `--level` filter; a rule ID shows it in full, with how to waive it. |
| `ion repo score [PATH]` | Any repo, made by ion-repo or not, measured against the grid's scored rules in about a second, without a token: a score out of 100 and one per pillar (every rule that applies weighs the same; rules outside the repo's stacks, or with nothing to look at, are left out), the three gaps to close first, then each gap with its reason, where it is, its source and what closes it, and the score again at the end so that a long list does not scroll it out of sight. Waived rules (`waivers.toml`) are shown apart. What the files cannot say, the GitHub settings (the default branch neither force-pushed nor deleted, plus a linear history when the repo does not merge with merge commits; secret scanning and push protection; Dependabot alerts and security updates; private vulnerability reporting on a public repo), is read through `gh` when it is logged in with admin rights on the repo, each gap with the direct link to its settings page; ion-repo never reads, stores nor prints the token. Without that access these rules are left out and the score says the settings are unknown, never a failure. A read is kept a day (`~/.cache/ion-score/forge/`) and skipped in CI, so a setting's detail stays on the owner's machine: the badge, a report to ion-repo and a CI log carry the score and the rule IDs alone. Files are read as they are: a source that is not UTF-8 is decoded (its byte order mark, then cp1252 or latin-1) and listed rather than read as empty, a binary file (a NUL byte in its first 8 KB) and a minified source (a line over 1,000 characters) are left out of the code rules. Coding without an agent is no fault: a rule about agent files (`AI-CONTEXT`) is out of the score, shown as advice only to a repo worked with one (a `.claude/`, `.cursor/`, `.codex/` or `.gemini/` folder), and a map of the repo counts wherever it is written (`README.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md` as well as `CLAUDE.md` or `AGENTS.md`). Stacks the grid does not cover yet (Java, .NET, PHP, Go…), known by a manifest or by their sources alone, are named; when none it covers is found, the score says it rests on the universal rules only. So are known packages no rule covers yet (Celery, SQLAlchemy, React…) and the rules waived again and again. In a terminal, ion-repo then offers to tell ion-repo, showing the exact lines that would leave and nothing else (never code, a path or a private package name): one issue per gap on GitHub, a 👍 when it is already open, a prefilled link without `gh`; "never" holds for the repo, and a line told once is not offered again. `--all` lists every rule and location, `--json` the report (schema 1), `--badge` a README badge, `--online` refreshes end-of-life dates from endoflife.date and reads the GitHub settings again. Nothing is written in the repo. `--roadmap`: what no converter closes, for Claude Code, sure gaps first then the smallest, each with its why, its places (file and line) and its proof; an approximate detector's places are marked "to confirm", and a false positive is dismissed for good by a waiver on its path (`ion repo waive ID --paths FILE --permanent`). `--roadmap --write` turns the items into tickets of `docs/backlog/backlog.md`, once each. `--rule ID`: that rule only, failing while its gap is open (the proof `/repo:modernize` waits for). `--against REF`: what changed since a commit, the score and the rules closed and opened, in Markdown (what `score.yml` comments on a pull request). |
| `ion repo bot [PATH]` | kiln-bot's run, what the reusable workflow `bot.yml` calls: on the branch `kiln/bot`, started again from the last commit (refused when a person committed on it), `ion repo update` in an ion-repo repo (`--no-update` to skip it) then `ion repo fix` (`--no-workflows` leaves out the commits that write `.github/workflows/`, which `GITHUB_TOKEN` may not push); `--body FILE` writes the pull request's description (the score before and after, the why and points of each commit); nothing when nothing changed. Your tree is never touched. |
| `ion repo pause NAME` | Keep the place of the Claude Code session it runs in (`--next` for the next step), in `~/.local/state/ion-repo/sessions/`: the next session start, in any repo, lists it above the first prompt with its age and `claude --resume <id>`; it leaves the list once resumed or its branch deleted. Run by the skill `/repo:pause`. Without `NAME`, proposes names drawn from the work at hand (the branch, the backlog's tickets in progress, the last commit), each with its ready command. |
| `ion repo backlog [--release NAME] [--archive]` | The map of `docs/backlog/`, computed and never written (`--archive` is the one write: it moves the closed tickets of past months from `done.md` to `done/YYYY-MM.md`, as `ion repo update` does once): production's version read from git (`git describe --tags` on `origin/main`), then each release in version order with its open tickets (ID, priority, status, size, session `<model> <effort>`, `Touches`, title), then the unplanned tickets (one whose `Release` names a missing file says so). `--release` keeps one release, by its name or its version. What `/repo:backlog` reads first, so a session opens only the files of the tickets it works on. A backlog not split yet (a single `backlog.md`) is read the same. |
| `ion repo session TICKET… [--effort E] [--note TEXT] [--agy] [--subagent]` | Print the line that opens a Claude Code session on backlog tickets: `cd` to the repo's main tree, `claude --model <model>` (the claude part of the ticket's `- **Session**: claude <model> <effort> · agy <model> <effort>` line, `sonnet` by default, `opus` when written; the old `sonnet high` form still reads; the highest of several tickets), the effort of that line (else `low` for XS or S, `medium` for M or L; the highest of several tickets; `--effort` overrides), `--name` the ticket's display name (`<repo>#T-NN_vX.Y.Z_<slug>`, its planned release read from `releases/`; several tickets: their IDs), and a short prompt that sends the session to the ticket (the brief), `/repo:worktree <branch>` (the field's, else `<type>/tNN`), `/repo:backlog start`, a failing test for a bug, `/repo:merge`. `--note` adds what only holds at launch (another session on the same files). `--agy` prints instead the equivalent line for Antigravity CLI, `cd <tree> && agy --model <model> --effort <effort> -i '<prompt>'`, from the same brief: the line's agy part, else derived (`opus` gives `gemini-4-neon`, `sonnet` `gemini-4-hydrogen`, the same effort); `ion repo update` writes that part into old lines. `--subagent` (one ticket) prints instead the brief an orchestrator gives the `ticket` subagent (`~/.claude/agents/ticket.md`): the ticket's file, its model and effort, its branch and worktree, the rules that leave the merge and the questions to the orchestrator, and the report to end with; it never merges nor asks the user. A closed ticket is refused, pointing to `done.md`. |
| `ion repo frame TOOL SKILL` | Print the two rules that frame an Ion tool's skill answer, `══ ◆ ion · <word> ═…═` and `═…═ /<word>:<skill> ══`, the tool named by its word whatever its plugin is called (`learn`, `ion-learn` and its old name `grog` all give `learn`), as wide as the terminal less 6 columns (Claude Code's bullet and code block padding). Claude's Bash has no terminal, so the width is read from the nearest ancestor process that has one (`/proc`, or `ps` on macOS), 80 columns without any (a cloud session); `--width` sets it. |
| `ion repo eval-skills` | In ion-repo's own repo: check that each skill of the `repo` plugin fires on the sentence meant for it, a thin wrapper over `claude plugin eval plugins/repo`. The cases live in `plugins/repo/evals/<case>/` (`prompt.md`: a user sentence tagged with its skill; `graders/`: a `tool_used: Skill` grader on that skill, or one that allows no skill at all for the should-not-fire cases tagged `none`). Each case is one Claude session on your own quota, so it locks what the defaults multiply: `--runs 1` (default 3), `--ablation none` (the default no-plugin arm doubles the sessions), `-j 1`, `--model opus` (Haiku does not choose its skills as Opus does), `--max-cost-usd` (2 by default), `--no-publish` (the report stays in `plugins/repo/evals/results/`, ignored by git). It runs the cases of the skills changed against `develop`, plus the `none` ones; `--skill NAME` (repeatable) or `--all` choose them. Before starting it prints the cases, the number of sessions and the command, then waits for `ok` typed three times at a terminal; without one (Claude's Bash) it refuses, so you run it yourself. `--dry-run` prints and stops. |
| `ion repo fix [PATH]` | Every gap a script can close, closed on a work branch `ion-repo/fix-<date>` by converters run in a throwaway worktree of the last commit (under `~/.cache/kiln/worktrees`, the installed `node_modules` linked and the `.env` copied for the checks): your tree, uncommitted changes included, is never touched and only the branch remains; a second run the same day takes over its branch when it holds only `ion repo fix` commits, otherwise opens `ion-repo/fix-<date>-2`, one commit per rule with its why and source. The repo's own checks run on the whole repo before and after each converter (`ion repo check --all` in an ion-repo repo, otherwise the lint, type and test commands its manifests declare, at the root and one folder down: ruff, mypy, pytest or a Django project's `manage.py test`, the `lint`, `typecheck` and `test` scripts of a `package.json` run by npm, pnpm, yarn or bun after its lock), each with a 10-minute timeout. Each check runs once before the first converter: one whose tool is missing (named, with how to install it), already red or timed out cannot judge and the summary says which and why; the green ones judge every converter, named in each commit (`Checked: …`). Each commit is proven: the rule's detector runs again (`fixed` when it passes, `partial` when a gap is left for judgment), the whole grid is compared before and after (a converter that turns another rule red is undone, a converter bug), and any error of a converter puts the tree back and the run goes on (`converter bug`). A converter that turns the checks red leaves the batch, never merged red, never dropped: its commit waits on a branch of its own (`ion-repo/fix-<date>-<rule>`), the failing output kept in the git folder, where `ion repo score --roadmap` hands the gap to Claude with its log and the branch. A rule a converter brings into play (the audit a new CI needs) joins the run. Each commit gives the points it won (`Score: 62 → 65 (+3)`), and so does the summary. A converter that touches a `Containerfile` or a `Dockerfile` also builds its image with podman (or docker): one that no longer builds is undone like a red check, unless it did not build before either. A repo with no check found is fixed anyway, each commit marked "unverified: no check found" (or with why none of its checks can judge). mypy checks the `files` its config names, `.` when it names none. Converters: actions pinned by SHA with their exact version in a comment, update cooldown, Dependabot for every ecosystem found (composite actions included), read-only workflow tokens, gitleaks, a minimal CI, the lint, tests and dependency audit (`uv audit`, pip-audit, `pnpm audit` or `npm audit`, also every Monday) an existing GitHub CI lacks as workflows of their own, an outsider's text (`${{ github.event.issue.title }}`) moved out of `run:` into the step's `env:`, a tracked `.env` taken out of git (left on disk, ignored, its keys in an `.env.example`; its secrets stay in the history, to rotate), obsolete backports removed, requirements files alone turned into a uv project (`pyproject.toml`, `uv.lock`, the `requirements` exported back from it), loose requirements compiled to exact versions by uv otherwise, ruff set up with its safe fixes, `@ts-expect-error`, images pinned by digest, Debian 13, a non-root user, compose services hardened (read-only filesystem, no new privileges, capabilities dropped) where each still starts under podman with it (built and started on a throwaway copy, at most 10 minutes, under a progress line), the others named and left as they were, runtimes moved off their end of life. The compressor (rules `DEAD-CODE` and `UNUSED-DEPENDENCIES`, out of the score while in trial) runs only when named: `ion repo fix --rule DEAD-CODE` removes the functions, classes, methods and files nothing calls (vulture, knip), `--rule UNUSED-DEPENDENCIES` the dependencies nothing imports (deptry, knip). Guards keep what a static tool cannot see (a framework's conventions and decorators, an override, a name in a template, a string or a config, code the tests ran, a plugin loaded by its entry points, tests and configs; security, parsing, time zones and text encoding are never touched); each removal is then proven in steps, the type checker then the tests compared one by one with a run before anything was removed, by batches split in halves until the one that breaks stands alone and stays. Without a passing test, nothing is removed. Those that need the network say so before starting. `--dry-run` shows the plan and the diff, nothing written; `--rule ID` for one rule. Ctrl-C stops it cleanly (throwaway copies and containers removed, the commits already made kept on the branch, exit code 130). Ends with the score before and after, and the points of each rule. `ion repo update` runs the same converters after the template, in place, left uncommitted with the template's changes for review, frozen and kept files untouched. |
| `ion repo doctor` | Check the machine (git, uv, gh login, pnpm, podman, Java, pre-commit, ion-repo release, Claude plugin) and the current repo (a venv moved with its repo, `node_modules` behind the lockfile); each problem comes with the command that fixes it. Changes nothing. |
| `ion repo ci [commit]` | Replay the repo's GitHub CI locally against throwaway PostgreSQL/Redis, and push the verdict as a git note (`--skip <job>`, `--no-push` to keep the note local, `--keep` the commit's worktree, `--cold` to ignore the tool caches kept between runs, `--status` for the verdict only). A job of an ion-repo workflow that cannot be replayed makes the verdict a failure; only a third-party workflow may stay not replayed. `infra.yml` jobs are replayed step for step (podman builds under a per-run tag removed afterwards, actionlint, shellcheck, Caddyfile, compose config). A private repo runs its CI this way by default (`ci_runner: local`): no GitHub minutes spent; a public one runs on GitHub, free. `ion repo set ci_runner=github` switches. |
| `ion repo contract` | Django + Nuxt: export `openapi.json` (ion-repo's `export_openapi`, otherwise drf-spectacular's `spectacular` in a DRF repo ion-repo did not generate) and regenerate the front's API types (`pnpm generate:api`, skipped and said when the front has no such script). |
| `ion repo completion [bash]` | Print a bash completion script (bash by default, the only shell for now) built from the parser; enable it with `eval "$(ion-repo completion bash)"` in `~/.bashrc`. |
| `charter` | Check the repo against its `charter.toml` (`--detail`, `--unverified`, `types`, `coverage`, `file <path>`, `versions`, `migrations [files]`); `charte` is its former name. |

When a newer ion-repo release is out on the machine's channel, a command typed in a terminal ends by offering to install it (GitHub asked at most once a day; after a no, the same release comes back a week later). Not in Claude Code, whose session start asks instead, not in `ion repo doctor`, not for a tool installed from a checkout; `ION_REPO_NO_UPDATE_CHECK=1` turns it off.

Release channel of the machine (`ion repo set channel=…`): `public` (promoted releases, the default), `internal` (candidates too) or `beta`, for ion-repo's own development: the tool runs ion-repo's `develop`, ion-repo's checkout, in the code directory, one of its folders or one level further, installed editable (`uv tool install --force --editable ~/code/kiln`), so a merge into `develop` is live at once, without a release (its dependencies too: when the checkout's `pyproject.toml` asks for a version the tool lacks, the next command installs the tool again from the checkout, then runs); `ion repo update` takes the template at the tool's pushed commit.


<p align="center">
  <img src="assets/kiln-grid.svg" alt="ion repo grid: the rules ion-repo stands behind, by theme, each with its level" width="680">
</p>
<p align="center"><i><code>ion repo grid</code>: the rules ion-repo stands behind today; <code>ion repo grid &lt;ID&gt;</code> shows one in full, as in the README.</i></p>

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
| `pypi_name` | A command-line tool published on PyPI under this name (the command keeps the project's name): `.github/workflows/pypi.yml` builds and publishes it at each release tag `vX.Y.Z`, its version taken from the tag, with build provenance on a public repo; it publishes with the PyPI token in the secret `PYPI_TOKEN` of the `pypi` environment (`/repo:token`), otherwise through trusted publishing (the publisher declared once at https://pypi.org/manage/account/publishing/: repository, workflow `pypi.yml`, environment `pypi`). Empty, the default: not published. |
| `license` | The license of a repo going public, as an SPDX ID: `MIT` writes `LICENSE` at the root (the year the repo was created, its `owner`), `license = "MIT"` in each `pyproject.toml` and a License section at the end of the README. Empty, the default: no license, the repo stays all rights reserved. |
| `java_package` | Root package of the Java sources. |
| `timezone` | Time zone of the project's calendar notions (dates are stored in UTC). |
| `worker` | Out-of-request work of a Django backend. `none` (the default below a large project): the template ships its own light path, a `jobs` app (an `OutboxEvent` table written in the caller's transaction, an APScheduler whose jobs live in the database, a heartbeat that the `scheduler` container's probe reads, a generic registry of day-before reminders, the nightly erasure of inactive accounts once `DJANGO_PRIVACY_RETENTION_DAYS` is set) and `mailing.deferred.send_after_commit` (a mail sent after `transaction.on_commit`); the `scheduler` service is in `compose.yaml` and in the VPS stack. `celery` (the default of a large project): the Celery chain the rules describe, which the project builds itself, the template shipping none of it. |
| `serena` | Serena for Claude Code (symbol navigation on big codebases). |
| `compact_window` | Claude Code's sessions: the context size, in tokens, at which a conversation compacts (`400000` by default, as every message re-reads the whole context; `1000000` keeps Claude Code's own; `claude --autocompact 1M` lifts it for one launch). |
| `deploy`, `vps_host`, `api_domain`, `vps_port`, `vps_db_port`, `site_url`, `deploy_branch`, `frontend_deploy` | Production: a hardened VPS (SSH host, API domain, the API's and the database's ports on 127.0.0.1 for a server shared with other projects, site address, deployed branch) for a Django backend, or for a Streamlit or Dash front alone (its image behind Caddy, no database), and a Nuxt front on Vercel. |
| `north_star` | The goal that orders the priorities of `docs/backlog/`. |
| `ci_runner` | Where the CI of a release branch runs: `local` (`ion repo ci`, no GitHub minutes, a private repo's default) or `github` (free for a public repo). |
| `desktop_macos` | A Tauri app only: `false` builds and tests on Windows alone, `tauri.yml` getting `runners: '["windows-latest"]'` (`true` by default: Windows and macOS). |
| `linux_sidecar_bin` | A Tauri app only: name of a binary of its Rust core that `tauri.yml` builds for Linux x86_64 (musl) and puts in `src-tauri/resources/` before each installer, for an app copying it into WSL (empty by default: no Linux job). Passed to the workflow as its `linux_sidecar_bin` input. |
| `update_bot` | kiln-bot: `off` (the default: a private repo pays its GitHub minutes), `weekly` or `monthly`; see [kiln-bot](#kiln-bot). |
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
- **A repo that passes ion-repo's own grid:** `ion repo score` gives a new project 100 (once `ion repo new`
  has locked its dependencies; a front with no backend still lacks a test). Dependabot for each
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
- **Optional production setups:** a hardened VPS deployment for Django (Caddy with automatic
  TLS, read-only containers, one image per commit, automatic rollback, daily backups with
  restore tests, the project's S3 buckets copied off the server too) and Vercel deployment for Nuxt fronts.
- **A backlog** (`docs/backlog/`: a file per typed `<repo>#T-NN` ticket in `tickets/`, its priority a field; a file per planned release in `releases/`, each ticket line ending with the command that opens its session; `README.md` the index, with the next free ID; `how-to.md` the format) that Claude Code's status line counts. `ion repo update` splits a former single `backlog.md` into it, no line lost.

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
    uses: antoine-tena/ion-repo/.github/workflows/django.yml@v0.4.15   # an ion-repo release tag
```

`django.yml`, `python.yml`, `maven.yml`, `pnpm.yml` (with `fetch_tags`, the git tags are fetched too: a fleet builds a site pinned to an older core from its tag), `tauri.yml` (a Tauri app on Windows and macOS runners: rustfmt, Clippy, `cargo test` over the whole workspace, the same tests on Linux beside them, then its installers as artifacts; with the `linux_sidecar_bin` input, a Linux job first builds that binary for musl and the installers embed it), `charter.yml`, `security.yml` (`uv audit`,
`pnpm audit`, OSV-Scanner for Maven and each `Cargo.lock`), `secrets.yml` (gitleaks), `api-contract.yml` (schema and front types in step with the code, no route broken against `main`'s schema by oasdiff: `breaking-base`, empty to skip; `oasdiff-levels.txt` and `oasdiff-ignore.txt` at the root tune its severities and list accepted breaks), `infra.yml` (podman build,
actionlint, shellcheck), `sbom.yml` (CycloneDX), `mutation.yml` (mutmut), `vercel.yml`, `bot.yml` (kiln-bot) and `score.yml` (the score's change on a pull request). `charte.yml`,
`securite.yml` and `contrat-api.yml` are their former names, kept as relays. Databases for tests run in
podman. See [`.github/workflows/`](../.github/workflows/).

### kiln-bot

The grid's fixes as one pull request, on a schedule ("Dependabot for your methods"). Paste this
in any repo:

```yaml
# .github/workflows/kiln-bot.yml
name: kiln-bot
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
    uses: antoine-tena/ion-repo/.github/workflows/bot.yml@v0.4.15
    secrets:
      token: ${{ secrets.KILN_BOT_TOKEN }}  # optional, see below
```

Every run starts the branch `kiln/bot` again from the default branch: `ion repo update` in an ion-repo
repo, then `ion repo fix`, each commit proven, and one pull request kept up to date with the score
before and after and the why of each commit; closed when nothing is left to propose. The catch:
a pull request opened with `GITHUB_TOKEN` does not start the repo's CI. Create a
[fine-grained token](https://github.com/settings/personal-access-tokens/new) on that repo only,
with *Contents*, *Pull requests* and *Workflows* set to read and write, and save it as the secret
`KILN_BOT_TOKEN` (or use a GitHub App's token). Without it, kiln-bot still runs, but
`GITHUB_TOKEN` may never push `.github/workflows/`: the commits that write there are left out and
named in the pull request, and the repo must allow it in *Settings*, *Actions*, *General*: "Allow
GitHub Actions to create and approve pull requests". `score.yml`, called `on: pull_request`, comments
on each pull request what it changes in the score (the rules it closes and opens); a fork's pull
request gets it in the run's summary only. In a generated repo: `ion repo set update_bot=weekly` (or
`monthly`).

## Claude Code plugins

ion-repo is also a [Claude Code](https://docs.claude.com/en/docs/claude-code) plugin marketplace; `ion repo install`, outside a repo, adds it and enables `ion-repo` for every session, or by hand:

```sh
claude plugin marketplace add antoine-tena/ion-repo
claude plugin install repo@ion-repo
```

| Plugin | What's inside |
|---|---|
| `repo` | Skills for the git workflow (`worktree` = a branch in its own worktree, `.env*` files copied, JavaScript dependencies installed and the main tree's mypy and ruff caches copied when the lockfile and tool config match (first `ion repo check` of annski: mypy 32 s, 3 s warm), `merge` = into `develop`, the branch's new duplicated code judged first (`ion repo clones`), and in a repo that ships a Claude Code plugin, the installed plugin updated after the push in the scopes where it is installed, then Claude Code to restart, `release`, `cleanup`, `review` = a branch's commits before they go public, and the whole repo before a release, `backlog`, `update` = self-update, `adopt` = bring an existing repo under ion-repo, `resize` = move a repo up or down ion-repo's sizes, what the new size brings or removes shown before the merge, `modernize` = the gaps of `ion repo score --roadmap` closed one at a time, tests first, each proven by `ion repo score --rule`), `report` (an ion-repo defect met in your repo becomes an issue or a PR, posted once you approve), `contribution` (an outside contributor's PR handled like a well-run open-source project: untrusted code read before anything runs, triage, review, a merge that credits them, nothing posted without your yes), `upstream-pr` (the other way round: a ticket sent as a PR to the maintainer of the repo you forked, on a branch of their layout with only that subject's commits, a title and a body written for a reader who does not see the fork and follow their conventions, shown first, opened only on your yes), `good-first-issues` (a small, steady stock of `good first issue` issues drawn from your backlog and reserved for newcomers, refilled as they get merged), `token` (a service token pasted once into a git-ignored `.<service>/` folder, never shown), `prompt` (a clean prompt, ready to paste, for a Claude Code session, a subagent, a system prompt or another model: the goal and why, the context this session holds, constraints, when it is done, the output expected; for a Claude Code session, the whole `cd <repo> && claude --model sonnet --effort low --name "…" "…"` command, ready to paste, the effort chosen for the work (`high` only for money, concurrency or production data); for backlog tickets, the line `ion repo session` prints, several sessions grouped so that no two edit the same files, as every command that opens a session for the user is written), `skill` (a skill of an Ion tool's plugin written or sharpened, after Anthropic's skill-creator: by default a light path, the intent drawn from the conversation, the `SKILL.md` in the plugin of the right craft, one trigger case not run, the docs, no session started; only on request or for a skill that misfires, the test loop of `references/eval.md`, trigger cases and near misses plus behavior cases with `llm` graders in `plugins/<tool>/evals/`, run by the user alone through `ion repo eval-skills` or the same locked `claude plugin eval` line, the report read failure by failure, the description rewritten until the cases pass) and `pause` (the session's place kept before leaving it: its name, where it stopped, the next step, listed above the first prompt of the next session in any repo with `claude --resume <id>`, until resumed or its branch deleted, by `session_start.py` through `paused.py`), `color` (another color for your bar in the chat, picked from a palette, more on request or any color you name, written as a Claude Code custom theme; and for the gray bar of what came from elsewhere, in `~/.claude/chat-colors.json`, the theme having no key of its own for it; and your messages on the right, like a messenger app, by `"person_side": "right"` in the same file), `names` (the names the chat shows above the messages, yours, your Claude's and those of what came from elsewhere, by default your git name, `Claude` and each one's own name, written to `~/.claude/chat-names.json`), `statusline` (another look for the status line, its style and its palette, `chat` and the one-hue ones offered first, each previewed before it is chosen, a palette offered by its four colors and what each means rather than its name, set with `ion repo set`), `look` (the three at once, in one form where each is kept by default; asked at session start in any folder once, then only when it offers something new, whatever the answer, "never" closing it, by `session_start.py` through `look.py`); the `debrief` output style (`output-styles/debrief.md`, shown as `repo:debrief`), the style of the repos ion-repo generates (`"outputStyle": "repo:debrief"` in their `.claude/settings.json`), offered by `/output-style` everywhere else, never forced: the message that closes a piece of work opens with one bold sentence giving the real git state (merged, pushed, worktree removed, or committed on the branch, not merged), then **◆ Done** (the three points that matter, a departure from the request always among them), **◆ Critical** (what is broken), **◆ To do** (at most three actions Claude can take, most urgent first, what was not really run among them as the action that checks it, except the long checks (full test suites, `ion repo ci`, end-to-end) that `/repo:release` alone runs, never a To do after a merge, the first `← recommended`, one `ok` starts it) and **◆ Blocked:** (only what Claude cannot do, its command in one `bash` block; work for a session in another repo given as the command that opens it with its prompt), a part with nothing in it left out, titles in the user's language, each line opening with its keyword, no diff nor file list; Claude writes freely when the format falls short, often for a long output; the skills that used to sum up in their own way (`merge`, `release`, `cleanup`, `review`, `update`, `adopt`, `/host:deploy` of ion-host) point to it; not forced, it leaves the style you chose in place: outside the generated repos your own `outputStyle` stays, and inside them `/output-style` writes your choice to `.claude/settings.local.json`, which wins over the repo's; hooks that guard protected branches and files (`branch_guard.py`, `protect_files.py`), refuse a `Claude-Session:` line in a commit message, and a `Co-Authored-By: Claude` on a machine set to `ai_trailers=never`, draw a colored bar beside each chat message (`chat.tsx`, a Claude Code mod: blue for the person, Claude's color for Claude, each under its name (`/repo:names`) with the time on the right, `HH:MM`, or `2 nov. 21:11` another day, the time the message was first drawn since Claude Code gives mods no message time, so a resumed session shows its resume time on old messages, gray with its own name for another session or a task, a name `/repo:names` and a color `/repo:color` change, theme colors so `/theme` changes them; your messages on the right when `person_side` is `right` in `~/.claude/chat-colors.json`, bar on the right and each line pushed right, Claude's and the gray ones staying left), check each edited file (`check_file.py`), and ask at session start (`session_start.py`, which also has the answer of any Keramos tool's skill framed by the two double-line rules `ion repo frame <tool> <skill>` prints at the terminal's width, `══ ◆ keramos · <tool> ═…═` above and `═…═ /<tool>:<skill> ══` below, each in a plain code block, with ion-repo's logo and what's new above the first prompt, `first_prompt.py`; a session started outside any repo, in `~` or `~/code`, gives Claude the repos below it, and Claude says in one line, with the command that restarts there, when a task belongs to one of them, since a repo's `.claude/settings.json` (its plugins, permissions and env) loads only from the launch folder, `place.py`; another session still running and at work on the same repo in the last ten minutes, worktrees included, is told to Claude at start and resume, which says so in one line and goes on in its own worktree, asking only when it needs one of those branches, `others.py`; a red integration branch is told to Claude, a run GitHub never started apart from a failure of the code): one question for every update waiting, "Update everything" or "Not now", carried out in order: the ion-repo tool (`/repo:update tool`, in ion-repo repos), the other Ion tools behind their source in any folder (`ion outdated` of `ion`: a tool from GitHub behind its `develop`, one from PyPI behind its latest release, never one installed `--editable`; ion-repo among them outside its repos) by `ion upgrade`, then the repo (`/repo:update repo`, which lays their pieces too), and a restart of Claude Code, each at the pace of an ion-repo update (`ion_tools.py`), adoption in your other repos ("Yes", "Later", "Never for this repo"), all paced by one goodwill score that each yes raises and each no lowers (`reminders.py`); a shared status line in four styles, redrawn every 5 seconds (`ion repo set statusline=…`, or `none` / `custom` to keep your own), in twenty-eight palettes (`ion repo set statusline_palette=…`, eight of a single hue, `blue`, `pink`…, a gray then the hue from the least to the most striking, `chat` the person's and Claude's colors of the chat, after the theme and `/repo:color`), dark or light after Claude Code's `/theme` that shows the context in tokens, its colour rising with what each message costs, in red once the prompt cache has expired (the next message writes it all again); condensed command output with [rtk](https://github.com/rtk-ai/rtk) (`rtk.py`). |
| `debrief` | The `debrief` output style of `repo` alone, picked with `/output-style` (`debrief:debrief`), without its skills, hooks or status line: for a machine that wants the end-of-work report and keeps its own git habits (`claude plugin install debrief@ion-repo`). |
| `kiln` | The `repo` plugin under its old name, kept for the machines still moving from kiln (the update command of kiln 0.4.10 installs `kiln@kiln`); `ion repo install --machine` replaces it by `repo@ion-repo`. Install `repo`. |
| `django` | Skills `migration`, `regen-api` (API types regenerated) and `postgres-read` (read-only PostgreSQL MCP). |
| `nuxt` | Skills `nuxt`, `vue-best-practices`, `vue-testing-best-practices`, `vitest` and `preview` (screenshots on three phones and a desktop, no MCP needed); `polish` only forwards to `/design:polish` of ion-design, where the visual audit of a page now lives. |
| `playwright` | The Playwright MCP server, in its own plugin because it starts node and a Chromium (about 1.5 GB) for the whole session: generated Nuxt repos list `"playwright@ion-repo": false`; turn it on with `"playwright@ion-repo": true` in `.claude/settings.local.json`. |
| `stripe` | Stripe MCP in test mode. |
| `serena` | Read-only [Serena](https://github.com/oraios/serena) MCP for symbol navigation in big repos. |

A repo that deploys to a server of its own (`deploy=vps`) gets `host@ion-host` instead, from the catalogue of ion-host, the family's hosting tool (`antoine-tena/ion-host`): skills `/host:deploy`, `/host:prod-logs` (read-only diagnosis) and `/host:prod-dump` (production copied into a throwaway database). The `vps` plugin they came from is gone: `ion repo update` enables `host@ion-host` in place of `vps@ion-repo` and rewrites `/vps:deploy` and its siblings where the project cites them.

Generated repos enable the right plugins for their stack automatically.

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
  next, astro, vite-react or tauri) `design@ion-design`, and in the studio's repos (`owner`, those tools being
  private) `words@ion-words` and `media@ion-media`. A repo that keeps its own settings file
  (`kept`) gets those plugins from `ion repo update` too: only additions, its own entries stay.
- **Files**: the tool's repo holds a `copier.yml` at its root (`_subdirectory: piece`,
  `_answers_file: .copier-answers.<tool>.yml`) and the `piece/` folder. `ion repo new` renders
  each piece after the template, `ion repo update` updates each one after it, a three-way merge
  with inline conflicts like the template's; frozen and kept files are spared the same way.
- **Answers**: `.copier-answers.yml` stays the one source. ion-repo passes all of its answers to
  each piece (a piece reads `title`, `vps_host`… without asking them); a piece's answers file only
  records its revision and the questions of its own. A piece reads these answers without
  declaring them: a `when: false` question is hidden, and Copier's update renders the new revision
  without it (`{{ name }}-heal.timer` rendered `-heal.timer`, the project's one deleted). Each
  piece follows its tool's releases (the latest tag, candidates on the `beta` channel), its
  revision apart from ion-repo's.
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

## Releases

ion-repo is used daily on a handful of real repos, including one in production. It is young, so it
numbers releases like Claude Code does: in `0.x`, every release bumps the patch, breaking changes
included (`0.4.1 → 0.4.2`), listed first in the release notes and migrated by `ion repo update`; the
minor only moves for a milestone. Strict semver starts at 1.0. Each release is first a candidate
(`v0.4.2-rc.1`) used on the author's own repos; it is promoted to `main` (`v0.4.2`) only once
it has soaked (24 hours since its tag and at least one repo updated to it; 2 hours, no repo
required, for a candidate of fixes only), its CI green (macOS and end-to-end tests included) and its update
rehearsed on a copy of each repo, so a release never needs an emergency fix. A promoted release
reaches PyPI (`uv tool install ion-repo`) and the Homebrew tap (`brew install
antoine-tena/ion/ion-repo`, then `brew upgrade ion-repo`; from the old `kiln` formula, Homebrew first asks for `brew trust antoine-tena/kiln`, then `brew upgrade kiln` follows the rename). `kiln-cli` and `keramos-kiln` had their last release at v0.4.11:
at its first run as a uv tool each installs `ion-sh` and `ion-repo`, removes itself and moves the Claude
Code catalogue; a failure leaves it working and prints the command that finishes. Projects are generated and updated from the latest release, pin ion-repo's workflows to
that exact tag, and `ion repo update` shows what changed in each release it applies (see
[`CHANGELOG.md`](../CHANGELOG.md)).
Linux, WSL and macOS are supported.

<p align="center">
  <img src="assets/kiln-update.svg" alt="ion repo update: a framed list of what is new in each release crossed, read from ion-repo's changelog" width="680">
</p>
<p align="center"><i>What <code>ion repo update</code> shows as it crosses a release, read from ion-repo's changelog.</i></p>
