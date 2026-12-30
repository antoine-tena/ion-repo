---
name: tighten
description: Tighten a whole repo's rigor - lint, strict typing, error handling, hard-coded constants and settings - beyond the Ion standard, on a plan the user approves. Use for "make the code stricter"; /repo:modernize closes the standard's gaps (`ion repo score --roadmap`), this starts where they end.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Sixth pass of the refactor order (safeguard, prune, dedupe, split, tidy, tighten,
document), after the code is smaller and well placed. Behavior unchanged: a change that alters
what a user sees (an error now raised, a value now read from a setting) is a decision, not a
tidy-up.

**Where it stops and `/repo:modernize` starts.** `ion repo score --roadmap` lists the gaps of the
Ion standard; `/repo:modernize` closes them one by one, strict typing among them when a rule asks for it.
`/repo:tighten` is the whole-repo pass over the same subjects beyond the standard: the project's own
lint and type settings raised module by module, every error path, every constant. Start with
`ion repo score --roadmap`: a gap listed there goes to `/repo:modernize`, not here.

## 1. Ready

- The working tree is clean. Branch `refactor/tighten-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- `git branch -a --no-merged <integration>` and `git diff --shortstat <integration>...<branch>`: list these branches to the user and warn against starting while a large branch stays unmerged — better merged first.
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results. Red: stop and say so.
  Code with no test around it: `/repo:safeguard` first, or a test written before each change.
- Count what is loose, to compare at the end: lint violations under the stricter settings, type
  errors under `strict`, bare or swallowed exceptions, literals in code.

## 2. Inventory, four kinds

- **Lint**: the rule sets the project could enable (ruff `select`, eslint presets) run in a
  dry mode, the useful families first (ruff: B, BLE, FBT, S, TRY, PL, A, DTZ, SIM, UP, RUF), style
  ones (D, CPY, COM, EM, PTH, TC) only on request; what an autofix closes alone is separated from what needs reading.
- **Typing**: `mypy --strict` or `strict: true` in `tsconfig`, counted per module; `Any`, casts
  and ignores listed.
- **Errors**: catch-alls, `except: pass`, errors turned into `None` or `false`, messages that say
  nothing, calls to the network, files or the database with no failure path.
- **Constants and settings**: numbers, URLs, paths, delays, limits and texts written in code,
  environment names read in many places. Each goes to one named constant or to the project's
  settings, with its default equal to today's value. User-facing texts stay in place unless
  repeated. A constant cannot be locked by the config: only lint rules lock.

## 3. Plan, approved before any change

One line per group: the module, the stricter rule, the count before, **what could differ for
whoever uses the app** (an error shown, a limit now configurable). An error handler that would
change what is caught or shown is left as it is unless the user accepts it. What stays loose on
purpose (a third party without types) and why. Stop for the user's yes (a subagent that cannot ask writes the plan in its report and stops, unless its orchestrator approved it).

## 4. Tighten

One module or one rule at a time, one commit each (`refactor: …`). Turn the setting up for that
module only (a rule with no violation at all is enabled for the whole repo in one commit), fix
what it reports, run the tests and type check, then lock it in the config (a
per-module override, a ratchet) so it cannot slip back. A fix that needs a change of logic is
dropped and reported; a bug met on the way is noted as a ticket (`/repo:backlog`), not fixed. Lint
and type settings in `pyproject.toml` may come from ion-repo's template: keep yours in a section of
their own, since `ion repo update` can conflict with them.

## 5. Done when

- The strict checks of the plan pass, and the config enforces them (a fresh violation fails).
- Tests, type check, lint and build give what they gave in step 1, with at least as many tests, each added one named (`test:` commits).
- What the plan left loose is listed, each with its reason or waiver.

Then `/repo:merge`, with the counts before and after and what was noted on the way as next steps.
