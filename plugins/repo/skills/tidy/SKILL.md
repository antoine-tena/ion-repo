---
name: tidy
description: Refactor a whole repo's structure and names (folders, files, modules, components), back or front, behavior unchanged, on a plan the user approves. Use when asked to tidy or reorganize the tree, rename files, or says the repo is badly organized.
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Moving and renaming only: a bug, a duplicate or a long file met on the way is noted for
the end, not fixed, so that the diff stays reviewable as renames and any change of behavior is a
mistake by definition.

## 1. Ready

- The working tree is clean. Branch `refactor/tidy-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- `git branch -a --no-merged <integration>`: list these branches to the user. Moves conflict with
  them; better merged first, or their authors warned.
- Run the project's tests, type check, lint and build, and keep the results. Red: stop and say so,
  since nothing could prove the moves afterwards. A check the project lacks is said in the plan.
- Record the public surface, to compare at the end: page routes, API routes or schema, database
  migrations state, command names.

## 2. Inventory

Read the repo map and the conventions, then the tracked files of the scope. Open a file before
judging its name: a name is wrong only against what the file does. Look for:

- the same thing arranged two ways (a `views/` folder here, `views_x.py` files there);
- loose files at the root of a package that form a group, and flat folders past about 15 files;
- a file away from what it belongs to;
- names that do not say the content, name a person, a ticket or a moment (`new`, `old`, `2`), use
  a suffix its neighbours do not, or mix languages;
- stray files (no extension, spaces in the name, leftover copies).

The framework's own layout wins over taste. Its traps:

- **Django**: an app label, a model or a migration file is data in the database, never renamed
  here. A moved command keeps `management/commands/<name>.py`.
- **Nuxt**: a file in `pages/` is a URL; a component in a subfolder takes a prefixed tag
  (`charts/price/Line.vue` → `<ChartsPriceLine>`) unless the config says otherwise.
- **Strings**: dotted paths in settings, mocks, `include()`, dynamic imports, Containerfiles, CI,
  docs. No type checker sees them.

## 3. Plan, approved before any move

One table per group: old → new, why in a few words. Apart, under **visible from outside**: what
changes a URL, an API field, a command, an environment variable or a stored name. Those are left
as they are unless the user accepts each. Say which files are deliberately not touched, and stop
for the user's yes.

## 4. Move

One group at a time, one commit each (`refactor: …`): `git mv`, then every reference. After each
group, `git grep` the old name and path (nothing left but history and archives), then the tests and
type check. A move that needs a change of logic to pass is dropped and reported.

## 5. Done when

- Tests, type check, lint and build give what they gave in step 1, with the same number of tests.
- The public surface is what was recorded, apart from what the user accepted.
- `git diff -M --stat <integration>` reads as renames and reference updates.
- Repo map and docs name the new places.

Then `/repo:merge`, with the branches to warn and what was noted on the way (duplicates, long
files) as next steps.
