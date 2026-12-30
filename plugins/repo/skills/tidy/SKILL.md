---
name: tidy
description: Refactor a whole repo's structure and names (folders, files, modules, components), back or front, behavior unchanged, on a plan the user approves. Use when asked to tidy or reorganize the tree, rename files, or says the repo is badly organized.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Moving and renaming only: a bug, a duplicate or a long file met on the way is noted for
the end, not fixed, so that the diff stays reviewable as renames and any change of behavior is a
mistake by definition.

## 1. Ready

- The working tree is clean. Branch `refactor/tidy-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- `git branch -a --no-merged <integration>` and `git diff --shortstat <integration>...<branch>`: list these branches to the user. Moves conflict with them; warn against starting while a large branch stays unmerged — better merged first, or its author warned.
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results. Red: stop and say so,
  since nothing could prove the moves afterwards. A check the project lacks is said in the plan.
- Record the public surface, to compare at the end:
  `python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/tidy/scripts/surface.py > "$(git rev-parse --git-dir)/surface.before"`
  (pages, routes, migrations, commands, environment names, package scripts, `[project.scripts]`,
  argparse options and subcommands). It reads file names and plain `path("…")` calls: routes
  declared another way (a DRF router) need the project's own listing too, such as its API schema.
  An empty result proves nothing (a CLI or a library shows its surface elsewhere): then also
  record each command's `--help` and one real output, before and after, and compare those.

## 2. Inventory

Read the repo map and the conventions, then the tracked files of the scope. Open a file before
judging its name: a name is wrong only against what the file does. These are habits to check, not
rules: the framework's layout or the repo's own settled habit can outweigh them. Look for:

- the same thing arranged two ways (a `views/` folder here, `views_x.py` files there);
- loose files at the root of a package that form a group, and folders where one has to search
  because several subjects are mixed (the number of files alone says nothing);
- tests that do not follow the code: they mirror its apps or folders;
- files sorted by kind where sorting by subject would keep together what changes together;
- a file away from what it belongs to: used in one place, it lives next to it; shared, in a
  shared place;
- one concept under two words, between modules or between back and front;
- a file named otherwise than what it holds (the class, the component);
- catch-all names (`utils`, `helpers`, `misc`, `common`) gathering unrelated things;
- names that do not say the content, name a person, a ticket or a moment (`new`, `old`, `2`), use
  a suffix its neighbours do not, or mix languages;
- stray files (no extension, spaces in the name, leftover copies, backups, generated files).

The framework's own layout wins over taste. Its traps:

- **Django**: an app label, a model or a migration file is data in the database, never renamed
  here. A moved command keeps `management/commands/<name>.py`.
- **Nuxt**: a file in `pages/` is a URL; a component in a subfolder takes a prefixed tag
  (`charts/price/Line.vue` → `<ChartsPriceLine>`) unless the config says otherwise.
- **Strings**: dotted paths in settings, mocks, `include()`, dynamic imports, Containerfiles, CI,
  docs. No type checker sees them.

## 3. Plan, approved before any move

The user must understand it without knowing the code. In this order:

1. A few plain sentences: what gets tidier, what stays the same for whoever uses the app.
2. The tree before and after, folders only, with a count or a few names in each.
3. **Visible from outside**: what would change a URL, an API field, a command, an environment
   variable or a stored name. Left as it is unless the user accepts each.
4. What is deliberately not touched.

The old → new table of every file is given only when asked. Stop for the user's yes (a subagent that cannot ask writes the plan in its report and stops, unless its orchestrator approved it).

## 4. Move

One group at a time, one commit each (`refactor: …`): `git mv`, then every reference. After each
group, `git grep` the old name and path (nothing left but history and archives), then the tests and
type check. A move that needs a change of logic to pass is dropped and reported.

## 5. Done when

- Tests, type check, lint and build give what they gave in step 1, with at least as many tests, each added one named (`test:` commits).
- The same script, run again and compared by `diff` with `surface.before`, shows no difference
  apart from what the user accepted.
- `git diff -M --stat <integration>` reads as renames and reference updates.
- Repo map and docs name the new places.

Then `/repo:merge`, with the branches to warn and what was noted on the way (duplicates, long
files) as next steps.
