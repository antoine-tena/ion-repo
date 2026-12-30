---
name: prune
description: Remove a whole repo's dead code - unused files, exports, dependencies and routes - scripts first (`ion repo fix`), then what only judgment sees, on a plan the user approves. Use when asked to remove dead code, unused files or dependencies, or says nothing calls this.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Second pass of the refactor order (safeguard, prune, dedupe, split, tidy, tighten,
document): less code first, so the next passes touch less. Removing only: a bug or a bad name met
on the way is noted for the end.

## 1. Ready

- The working tree is clean. Branch `refactor/prune-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- `git branch -a --no-merged <integration>` and `git diff --shortstat <integration>...<branch>`: list these branches to the user and warn against starting while a large branch stays unmerged — better merged first.
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results. Red: stop and say so,
  nothing could prove a removal afterwards. A main journey with no test: suggest `/repo:safeguard`
  first; without it, remove only what a test executes and list the rest in the plan.
- Record the public surface, to compare at the end:
  `python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/tidy/scripts/surface.py > "$(git rev-parse --git-dir)/surface.before"`
  An empty result proves nothing (a CLI or a library shows its surface elsewhere): then also
  record each command's `--help` and one real output, before and after, and compare those.

## 2. The scripts first, no token spent

`ion repo fix --rule DEAD-CODE --dry-run` then `--rule UNUSED-DEPENDENCIES --dry-run`: the plan of
each (vulture, knip, deptry), nothing written. Both rules are on trial: each removal is proven by
types and tests before it is kept. Show the plan to the user, then run each without `--dry-run`:
one commit per rule, which `fix` makes on its own branch (`ion-repo/fix-<date>`): merge that
branch into this one. An empty plan runs nothing. A removal a script undid because a check failed
is left to step 3. If `fix` itself fails ("unknown detector kind"), report the error as a defect
of the tool and go on with step 3.

## 3. What the scripts cannot see

Read the repo map, then look for what is unused in a way no static tool follows:

- **Files and exports** nothing imports, with a name built by string (dotted paths in settings,
  dynamic imports, plugin entry points, templates, management commands, CI, Containerfiles,
  docs): `git grep` every candidate's name before judging it.
- **Routes and endpoints** no page, client or test calls. Outside callers (a mobile app, a
  partner, a webhook, a cron) leave no trace here: a route is removed only when the user says
  nobody outside uses it.
- **Dependencies** only a script or a test uses, moved to the dev group rather than removed.
- Parameters, options and fields no caller ever sets (judgment: a point kept so a test can inject
  something stays).
- Commented-out code, unused settings and environment names, feature flags nobody reads, stale
  fixtures.

Framework traps: a Django model, migration or app label is data in the database, never removed
here; a Nuxt file in `pages/` is a URL.

## 4. Plan, approved before any removal

One line per group: what goes, how it was found, what stays visible for whoever uses the app
(nothing, ideally: any route or command that goes is named). What looks unused but is kept (a
public API, a hook the framework calls by name) and why. Stop for the user's yes (a subagent that cannot ask writes the plan in its report and stops, unless its orchestrator approved it).

## 5. Remove

One group at a time, one commit each (`refactor: …`). After each group, `git grep` the names
(nothing left but history and archives), then the tests, type check and lint. A removal that makes a
check fail is dropped and reported: it was not dead.

## 6. Done when

- `ion repo fix --rule DEAD-CODE --dry-run` and `--rule UNUSED-DEPENDENCIES --dry-run` find
  nothing; what they still list is waived with a reason (`ion repo waive`, the user's yes).
- Tests, type check, lint and build give what they gave in step 1, minus the tests of the code
  removed, each named.
- The surface script, run again, shows no difference apart from the routes the user accepted.

Then `/repo:merge`, with the figures (files, exports, dependencies, lines removed) and what was
noted on the way as next steps.
