---
name: dedupe
description: Merge a whole repo's duplicates - look (two buttons or cards alike), behavior (one job done two ways), logic (copied code) - on a plan the user approves. Use when asked to deduplicate, factor out, unify components, or says the same thing is done twice.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Merging duplicates only: a bug, a long file or a bad name met on the way is noted for
the end, so that the diff stays reviewable.

## 1. Ready

- The working tree is clean. Branch `refactor/dedupe-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- `git branch -a --no-merged <integration>` and `git diff --shortstat <integration>...<branch>`: list these branches to the user. They may copy or edit the code about to be merged; warn against starting while a large branch stays unmerged — better merged first.
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results. Red: stop and say so,
  since nothing could prove the merges afterwards.

## 2. Inventory, three kinds

Read the repo map first: a shared component, helper or service that already exists is the home the
copies should move to.

- **Logic** (copied code): `ion repo clones --all` lists every duplicate of the repo, renamed and
  near-identical ones included, without a token. It flags what only looks alike (imports, package
  `__init__.py`, settings, fixtures, test data): read both sides before keeping a line.
- **Behavior** (one job written two ways, so no tool sees it): list the helpers, composables,
  hooks, services and clients by what they do, and grep for the signals of a job done by hand
  (date and money formatting, units and constants, platform detection, fetching with loading and
  error states, pagination, validation, permissions, retries).
- **Look** (the same element drawn twice): list the components by role (button, card, modal, table,
  empty state, form field) and the repeated blocks of markup and styles, read in the code.
  No screenshot comparison: it costs too many tokens; offered only if the user asks for it.

## 3. Plan, approved before any change

The user must understand it without knowing the code. One line per group: what exists twice or
more, what will remain, and **what will differ for whoever uses the app** (a colour, a spacing, a
message, an order). Each difference between copies is decided here: dropped when nothing depends
on it (callers, tests, API contract), otherwise the user chooses; a difference nobody sees is not
a parameter worth adding. Say what stays duplicated on purpose (two that will diverge, repetition
in tests or data) and why. Most lines first. Stop for the user's yes (a subagent that cannot ask writes the plan in its report and stops, unless its orchestrator approved it).

## 4. Merge

One group at a time, one commit each (`refactor: …`). When no test runs the code about to change,
first write tests that pin what each copy does today, green, committed on their own (`test: …`).
Then keep one, or write the shared one next to the code that uses it, point every caller to it,
delete the copies (`git grep` their names: nothing left), run the tests and type check. A merge
that needs more flags than the code it saves, or saves no line and no risk of the copies
diverging, is dropped and reported. Where no test executes the code, compare the output of the
command or page before and after as well.

## 5. Done when

- Tests, type check, lint and build give what they gave in step 1.
- `ion repo clones --all` lists only what the plan said would stay.

Then `/repo:merge`, with the figures (groups merged, lines removed), what stays duplicated and what
was noted on the way as next steps.
