---
name: release
description: Ships a release: release/vX.Y.Z branch, full checks, announcement, main tagged, deployment, back into develop. Use to release, ship, deploy a version, or for an urgent production fix.
argument-hint: "[vX.Y.Z] [develop commit]"
---

Only a release reaches production: `develop` integrates without full CI (`/repo:merge`), the release runs every check. Git Flow: `release/vX.Y.Z` from `develop` takes only fixes, merges into `main` (tag `vX.Y.Z`) and back into `develop`. Urgent production fix: same path from `main`'s latest tag, on `hotfix/vX.Y.Z`.

Read first the project's `CLAUDE.md` (`[RELEASES]` or "Releases"): announcement (what's-new, email), deployment commands, extra checks. Stop if `production: false` in `.copier-answers.yml` (no production: `main` stays the initial commit, the work stays on `develop`; `ion repo set production=true` to ship) or if there is no production `main`. Talk in the user's language. Never switch the main tree's branch: each in `.claude/worktrees/<name>` (`release-vX.Y.Z`, `main`).

## ion-repo's own repo
No production: the tag publishes. These replace the steps below.
1. `ion repo version`: candidates, proposed number, plan tickets still open.
2. `ion repo version cut` (`--minor` for a milestone decided by its owner): branch `release/vX.Y.Z` in `.claude/worktrees/release-vX.Y.Z`, `CHANGELOG.md` drafted, numbers bumped. Rewrite the entry for users (breaking first, each with its conversion by `ion repo update`; keep `- **After updating**: …` lines, which become backlog tickets), delete the draft line, commit; `ion repo version cut` again: full checks, tag `-rc.N` pushed. Candidate fix: `fix:` commit, `cut` again.
3. `ion repo version promote` when `ion repo version` says ready (`--urgent` only if its owner asks: no soak nor repo, green CI still required): tag on its exact commit, merged into `main` and `develop`; `pypi.yml` makes the GitHub Release (ion-repo is on no package index).
4. `ion repo update --all` only with the user's yes.

## 1. Choose
- `git fetch origin --tags --prune`. Previous: `git describe --tags --abbrev=0 origin/main`. In-flight releases: `git branch -r --list 'origin/release/*' 'origin/hotfix/*'`.
- Candidate: argument, else `origin/develop`. Urgent fix: latest tag plus only the fix's commits (`git cherry-pick`).
- Number: argument, else project's `CLAUDE.md` (ion-repo: next patch, breaking included, minor only for an owner-decided milestone; `ion repo version` proposes), else semver as `vX.Y.Z`, never `v2`: next minor with `feat`, next patch with only fixes, next major only for a breaking change after 1.0; the first release is `v0.1.0`. Must be free: not an existing tag and not an `origin/release/*` or `origin/hotfix/*` branch (if one is already open, bump past it).
- Changes: `git log --first-parent --format='%h %s' <previous>..<candidate>`. Work left out: take an older candidate, don't undo code on the release.
- `/repo:review --repo`. The release note says clearly what a poor subject hides.

## 2. Cut
`git worktree add .claude/worktrees/release-vX.Y.Z -b release/vX.Y.Z <candidate>`, ready it, then push at once (`git push -u origin release/vX.Y.Z`, or `hotfix/vX.Y.Z`) to reserve the version number before step 3; if the push is rejected because the branch already exists on `origin`, another session just claimed it — remove the worktree/branch and pick the next free number. Then only `fix:` commits, never a feature.

Ready a worktree before anything is pushed or deployed from it (`git worktree add` leaves it bare: no `node_modules`, `.env` or `.vercel/`, so hooks and deploy fail): `bash "${CLAUDE_PLUGIN_ROOT}/scripts/prepare-worktree.sh" <worktree>`, then `bash .claude/worktree-setup.sh <worktree>` from the worktree when the repo has that file. A lockfile changed by a merge: install again in that tree before its next push.

## 3. Risks since previous release
- **Migrations** (`*/migrations/`): schema, data, reversible? Deployment applies after backup; flag irreversible.
- **Settings**: new env variables (`config(`, `runtimeConfig`, `.env.example`); the host's secrets below cover what `.env.example` declares, check the others exist in production.
- **API contract**: routes or fields removed or renamed in `openapi.json`; a cached front calls the old one. Deploy API, then front.
- **Flags**: features shipped off, planned production state.
- **Dependencies** added or major-bumped.

**Host secrets**, at every deployment to a host, before the go-ahead: every name `.env.example` declares for what that host runs is set there. Names only: never open the host's `.env`, never read or print a value. From the release worktree, one `--example` per deployed `.env.example`:
- Cloudflare Workers (`wrangler.jsonc`; from the front's folder; a `vars` entry of the config counts):
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/host_secrets.py" --example .env.example --wrangler wrangler.jsonc --set "ion repo token {name} --to 'pnpm exec wrangler secret put {name}'" -- pnpm exec wrangler secret list
```
- VPS (`<host>` and `<remotePath>` from `config/vps/project.json`):
```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/host_secrets.py" --example backend/.env.example --set "ion repo token {name} --to 'ssh <host> \"{ echo; printf {name}=; cat; echo; } >> <remotePath>/backend/.env\"'" -- ssh -o BatchMode=yes <host> "sed -nE 's/^[[:space:]]*(export[[:space:]]+)?([A-Za-z_][A-Za-z0-9_]*)=..*/\2/p' <remotePath>/backend/.env"
```
Another host: the same script, with a command that lists the names one per line. Exit 1: the release stops; give the user each printed command, to run in their own terminal (`/repo:token`), then run the check again. Exit 2: nothing proven, say why. A variable marked `optional` (on its line or in the comment above) only warns: name it at the go-ahead. A commented-out line declares nothing. Never mark a variable optional to pass the check: that is the user's call.

## 4. Announcement
Per `CLAUDE.md`, which keeps where it goes and how it is sent. Check it exists for `vX.Y.Z`, describes the risks found, promises neither work left out nor a feature behind a flag staying off. Otherwise write it on the release: through `/words:announce vX.Y.Z` when the `words` plugin is installed (`claude plugin list`), else by hand; either way **have the user approve the text**.

## 5. Full checks
`ion repo ci release/vX.Y.Z` (or GitHub CI on the branch): every job. Failure: for each failing file, first `git log <release>..origin/develop -- <file>` (`<release>` = the release branch): a cut older than `develop` may already have its fix there; cherry-pick (`-x`) a test-only or fix-only commit, never a feature. Otherwise fix on the release, commit, rerun until green. Report jobs not replayed. `ion repo check --all --tests` on the release branch appends the run to the repo's test ledger (`docs/exploitation/test-ledger.md`: stage durations, 30 slowest tests, tests retried); commit that change on the release, read it against the previous run, and name a slower stage or a new flaky test in the report. A flaky test gets `@pytest.mark.quarantine(until="YYYY-MM-DD")` (a fortnight at most), never a permanent skip.

## 6. Go-ahead
Show briefly: number, changes, risks, announcement, CI verdict, rollback (previous release). Flag any fix that bumps a dependency's major version, never taken silently. For a CLI tool (`backend: cli` or `pypi_name` set in `.copier-answers.yml`), state explicitly whether the tag will publish on PyPI (`pypi_name` set and `pypi_publish: true`, `.github/workflows/pypi.yml` present) or stay on GitHub only. Wait for agreement: this is production.

## 7. Merge and tag
```bash
git worktree add .claude/worktrees/main main
# ready it (step 2), again after the merge if it changed a lockfile
git -C .claude/worktrees/main merge --no-ff release/vX.Y.Z -m "Release vX.Y.Z: <summary>"
git -C .claude/worktrees/main tag -a vX.Y.Z -m "Release vX.Y.Z" -m "<changes, one line each>"
git push origin main vX.Y.Z && git worktree remove .claude/worktrees/main
```
`main`'s commit holds the release's files: the deploy script accepts its `ion repo ci` verdict (`green-ci.sh`), no CI replay.

## 8. Deploy
Project's commands (often `scripts/ops/deploy-backend.sh --dry-run`, then without, then `deploy-frontend.sh`; dashboard alone: `deploy-frontend.sh` only), API before front. Then check: script's smoke test, production logs a few minutes (project's diagnosis skill if any), announcement visible. Breakage: back to the previous release via the project's procedure, and say so.
**Prove the deployment started**: a merge into `main` is not one (a Git build tied to the repo's old owner builds nothing, silently).
- Cloudflare Workers (`wrangler.jsonc`; the push deploys), right after the push, from the release worktree (the front's folder): `python3 "${CLAUDE_PLUGIN_ROOT}/scripts/deployment_started.py" vX.Y.Z -- pnpm exec wrangler deployments list --json`. It reads for one minute. Exit 1, "no deployment started": stop, never wait longer; report it with the likely causes (Git build disconnected or tied to another repo, production branch other than `main`, build failed or still running) and the direct link to the settings, `https://dash.cloudflare.com/<account_id>/workers/services/view/<worker>/production/settings` (`ion host worker check <worker>`, when installed, compares the linked repo with `origin`). Exit 2: nothing proven, say why.
- VPS: the running image's tag, the server's `/opt/<name>/DEPLOYED` (over `/host:prod-logs`'s connection), is `git rev-parse vX.Y.Z^{commit}`. Another commit: "no deployment started", stop, naming the deploy script's failure.

No deployment (no `scripts/ops/deploy-*.sh`, no `wrangler.jsonc`, nothing in `CLAUDE.md`): release ends at the tag on `main`; say so, go to step 9.
PyPI command (`.github/workflows/pypi.yml`, `ion repo set pypi_name=… pypi_publish=true`): pushed tag deploys, version `X.Y.Z` from `vX.Y.Z`. `gh run watch`, then check the JSON API `https://pypi.org/pypi/<pypi_name>/X.Y.Z/json` (the project HTML page returns 200 from an anti-bot page); a red run names its step. First tag needs either a `PYPI_TOKEN` secret in the `pypi` environment ("Entire account" to create the project, `/repo:token`), or a publisher on https://pypi.org/manage/account/publishing/ (repository, workflow `pypi.yml`, environment `pypi`). A PyPI version can never be re-uploaded: fix a broken one with the next tag.

Actions blocked (billing): don't wait on a queued run, whose job can sit for minutes before the refusal shows in its annotations; `gh run cancel` it, so it cannot publish later, and publish from the machine. The repo stays untouched:
```bash
dir="$(mktemp -d ~/.cache/publish.XXXXXX)"
git archive vX.Y.Z | tar -x -C "$dir"
cd "$dir"                                              # then the backend directory, if any
uv version --frozen X.Y.Z
uv build --out-dir dist
uvx --isolated --from dist/*.whl <command> --version   # and --help of each area
UV_PUBLISH_TOKEN="$(cat <repo root>/.pypi/token 2>/dev/null || secrets get <repo>/.pypi/token)" uv publish dist/*
```
Then check the JSON API as above and delete `$dir`. Token: only the repo's own `.pypi/` (its file, else Bitwarden by `secrets get`), never printed. None: stop, `/repo:token`; another repo's only with the user's yes. Say in the report that this upload has no build provenance (`attest-build-provenance` runs only on GitHub). `pypi.yml` stays: budget back, the next tag publishes with provenance; meanwhile a failed run per tag is the only cost.

## 9. Merge back, tidy
```bash
git merge --no-ff release/vX.Y.Z -m "Merge branch 'release/vX.Y.Z' into develop"   # from develop
git push origin develop
git worktree remove .claude/worktrees/release-vX.Y.Z
git branch -d release/vX.Y.Z && git push origin --delete release/vX.Y.Z
```
Lockfile conflict (`uv.lock`, `pnpm-lock.yaml`, `package-lock.json`): never side with one branch, which silently drops the vulnerable packages the release raised. Keep `develop`'s manifest, raised to at least the release's versions of those packages, and relock (`uv lock`, `pnpm install --lockfile-only`, `npm install --package-lock-only`). Then audit before the merge commit (`uvx pip-audit` on `uv export --frozen`, `pnpm audit`, `npm audit`): a high or critical finding the release had fixed refuses the merge-back.

Report in the `repo` plugin's `debrief` format (`output-styles/debrief.md`); a failed health probe or smoke test is a `Broken:` line.
