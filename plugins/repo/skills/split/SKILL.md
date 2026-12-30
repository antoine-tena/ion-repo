---
name: split
description: Split a whole repo's files and functions over the size limits (300 and 30 lines) by responsibility, behavior unchanged, on a plan the user approves. Use when asked to cut big files or long functions, enforce a max size, or says a file is too long.
disable-model-invocation: true
argument-hint: "[back|front|all]"
---

Scope asked for: `$ARGUMENTS`; otherwise ask: back, front or all. Talk to the user in their
language. Cutting only: a bug, a duplicate or a bad name met on the way is noted for the end, so
that the diff reads as moves.

## 1. Ready

- The working tree is clean. Branch `refactor/split-<scope>` the way the project's rules say
  (`/repo:worktree`, or a plain branch where they forbid worktrees).
- `git branch -a --no-merged <integration>` and `git diff --shortstat <integration>...<branch>`: list these branches to the user and warn against starting while a large branch stays unmerged — better merged first.
- Run the project's tests, type check, lint and build (`ion repo check --all --tests`; the build only when the project has one), and keep the results. Red: stop and say so,
  since nothing could prove the cuts afterwards.
- Record the public surface, to compare at the end:
  `python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/tidy/scripts/surface.py > "$(git rev-parse --git-dir)/surface.before"`
  An empty result proves nothing (a CLI or a library shows its surface elsewhere): then also
  record each command's `--help` and one real output, before and after, and compare those.

## 2. Inventory

- `python3 -I ${CLAUDE_PLUGIN_ROOT}/skills/split/scripts/sizes.py <folders of the scope>` lists the files and Python
  functions over the limits. The project's own limits win (`charter.toml`, its rules): pass them
  with `--file-lines` and `--function-lines`.
- JavaScript, TypeScript and Vue functions:
  `npx eslint --rule 'max-lines-per-function: [warn, {max: 30, skipBlankLines: true, skipComments: true}]' <folders>`.
- Open each file listed. A long file holding one thing (a table of data, a schema, a flat list of
  routes) is often better left whole: say so, and waive it where the project has a ratchet.

## 3. Plan, approved before any cut

The user must understand it without knowing the code: the files, largest first, each with what it
will become, one line per new file saying its single job; what is left whole and why. A cut that
can only be named `part2`, `utils` or `helpers` has not found the responsibility: rethink it. Stop
for the user's yes.

## 4. Cut

One file at a time, one commit each (`refactor: …`). Move code as it is, then update the imports;
no rewrite in the same commit. A long function is cut into named steps only when each step reads
on its own. After each file, `git grep` the moved names, then the tests, type check and lint. Where no
test executes the code (check with coverage; a test that only names it does not count), write one first that pins what it does (`test: …`).

- **Django**: a `models/` package imports every model in its `__init__.py` and keeps the app
  label, so no migration appears (check with `makemigrations --check --dry-run`).
- **Vue, React**: a growing component becomes a folder, its entry point and its sub-components;
  Nuxt prefixes a subfolder's tag unless the config says otherwise.
- **Strings**: dotted paths in settings, mocks and dynamic imports follow by hand; no type checker
  sees them.

## 5. Done when

- Tests, type check, lint and build give what they gave in step 1, with at least as many tests, each added one named (`test:` commits).
- The same script, run again and compared by `diff` with `surface.before`, shows no difference.
- `sizes.py` lists only what the plan left whole; where `charter.toml` holds a size ratchet, its
  budget is lowered to the new figure in this branch, so the debt cannot come back.
- Repo map and docs name the new places.

Then `/repo:merge`, with the figures before and after and what was noted on the way as next steps.
