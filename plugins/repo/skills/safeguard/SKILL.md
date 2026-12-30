---
name: safeguard
description: Put a safety net under a whole repo before refactoring - tests that pin what the code does today, main journeys first, no change to the code. Use when asked to add tests before touching old code, pin its behavior, or says refactoring without tests is risky.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. First pass of the refactor order (safeguard, prune, dedupe, split, tidy, tighten,
document): every later pass proves itself with these tests. Writing tests only: the code under
test is never edited, a bug met on the way is pinned as it behaves and noted for the end.

## 1. Ready

- The working tree is clean. Branch `refactor/safeguard-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results. Red already: stop
  and say so, a net cannot be laid on code that fails.
- Measure what the tests already run (the project's coverage command, else the coverage plugin
  its test runner has configured, else none): the gaps are where the work is.

## 2. Inventory, the main journeys

Read the repo map, the README and the routes, pages and commands. A journey is what a user of
the app does from start to end (sign up and log in, place an order, pay, export), what a caller of
the library or CLI does, and every place money, personal data or permissions are decided. List
them by importance, then mark which ones a test already runs from end to end. Look first at the
code the later passes will move: the biggest files, the duplicates (`ion repo clones --all`), the
dead-looking code.

## 3. Plan, approved before any test

One line per journey: what it does, the kind of test that pins it (API call, command, component
or page test on its text and state, never a screenshot), what stays unpinned and why (a journey
needing a service nobody can run here). The user must understand it without knowing the code.
Stop for the user's yes (a subagent that cannot ask writes the plan in its report and stops, unless its orchestrator approved it).

## 4. Pin

One journey at a time, one commit each (`test: …`), made only once the test is proven (below) and
lint and type check are green on it. The test asserts what the code returns,
stores or shows today, strange or wrong included: it is a photograph, not a judgment. A date, a
random value or an order that changes is frozen or left out of the assertion, never a reason for
a flaky test. Use the project's own test tools and fixtures. Code that cannot be tested without
changing it is reported in the plan's follow-up, not changed here.

Prove each test once: break the behavior in the working tree (a line changed, never committed),
see the test go red, restore the file with `git checkout`. A test that stays green proves nothing.
Never break what isolates the test from the real world (a fake machine, a test database, a stubbed
payment): code that kills processes, pays or deletes must not run for real under a mutation.

## 5. Done when

- Each main journey of the plan is covered and the whole suite is green, run twice with the same
  result.
- The tests fail when the behavior breaks (step 4's check).
- No line of the code under test is changed (`git diff <integration> --stat` shows test files
  only).

Then `/repo:merge`, with the journeys pinned, the ones left out and the bugs noted on the way as
next steps. `/repo:prune` comes next.
