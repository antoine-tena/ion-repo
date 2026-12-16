# ion-repo#T-180 · The test suite renders each set of answers once, and copier stops asking git per file
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — merged into develop on 2026-12-07; left: a copier release with the upstream fix, then the version bumped here; the suite under 90 s at rest (117 s on 16 December)
- **Opened**: 2026-10-24
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: no backend; migration no; API contract no; tests/
- **Origin**: antoine, 24 October 2026: how to make ion-repo much faster without changing a single
  feature?

Measured that day on 16 cores: `uv run pytest -q` takes 56 s, every `ion repo version cut` waits
for it, and copier's renders are 696 s of the ~900 s the workers spend (77 %). The suite renders
223 times for 164 distinct sets of answers; one render takes 1.0 s alone, 3 to 4 s under the
load of 16 workers.

Measured again on 7 December 2026 (load of 11 to 18 from other sessions, so noisy): 203 s, 1,088
tests. One Django + Nuxt render now takes 3.4 to 3.9 s alone: 132 files, 1,813 Jinja compilations
for 591 paths, as copier compiles every path and string again. With compiled sources kept in
memory: 1.9 to 2.3 s; without copier's git call per file as well: 1.5 to 2.1 s. The six longest
tests (28 to 38 s) are in `test_moved_dirs.py` and `test_adopt.py`: several renders each, and a
clone of the repo for the first. The one red test, which stopped `-x`, was a stale assertion in
`test_session.py`, fixed that day.
- [x] First, the biggest gain for the least code: `jinja2.Environment.compile` memoized in
  `tests/conftest.py` for the whole worker, keyed by source, name, file name and the environment's
  syntax options and extensions. Tests only: ion-repo itself keeps Jinja as it is.
- [x] A render cache for the session, keyed by template, `vcs_ref` and answers: each set is
  rendered once, then copied into the test's `tmp_path` (the tests that edit the render keep
  their own copy). 59 renders saved, about a quarter of the render time.
- [x] Tests that only read the default render share one, per module.
- [ ] Upstream fix in copier: `Worker._sync_git_index_executable_bit` (`copier/_main.py`, 9.18.2)
  runs `git config --type=bool --get core.fileMode` once per rendered file, 62 times per render (132 on 7 December);
  read once per worker. Measured: 1.01 s → 0.84 s per render (−17 %), which `ion repo new` and
  `ion repo update` gain too. A pull request to copier, then the version bumped here.
- [x] Suite time before and after written in the merge commit.

Status notes (2026-12-07, branch work):
- Done in `tests/conftest.py` only: the compile memo (autouse at import), and a session `render_cache`
  fixture wrapping `copier.run_copy` for the plain call (this repo's template, `defaults`, answers in
  `data`, empty destination): rendered once per run for all xdist workers (flock), copied with
  `copytree` into each test's directory. Other calls (clones as template, updates, adopt with skips) go
  to copier unchanged. The third box is covered by it: every test reading the default render gets a copy
  of the one render, no test file edited, none removed.
- Suite, same machine under other sessions' load: before 378 s (1,089 tests, load 33-42), after 167 s
  (same tests, load 20-33). Not the 16 cores at rest: the 90 s target is unverified, the machine never rested.
  What remains slow: the six tests that render from a clone of the repo (`test_moved_dirs.py`,
  `test_adopt.py`, `test_deleted_skips.py`), 20-33 s each, which the cache cannot share.
- Copier patch: not to send. copier-org/copier#2960 ("perf: read core.fileMode once per run", another
  author, merged 2026-12-16, commit 74171e2) does it. Not released that day (latest v9.19.1, without
  it): once a release holds it, bump the minimum in `pyproject.toml` and `uv.lock`, then tick the box.

Status notes (2026-12-16):
- `uv run pytest -q` on the 16 cores, load 5.6 at the start (other sessions, not at rest), one run:
  117 s, 1,422 passed, 108 skipped, 3 failed. The 90 s target is not reached and not measured at rest.
  Longest tests 15 to 18 s (`test_deleted_skips.py`, `test_moved_dirs.py`, `test_adopt.py`).
- The 3 failures also fail alone (`-n 0`), on code of develop (this branch changes this ticket only):
  `test_install.py::test_a_bare_machine_gets_the_command_the_catalogue_and_the_plugin` (expects
  `uv tool install ion-repo`, the command installs from GitHub),
  `test_token.py::test_generate_saves_and_pipes_without_printing` (its fake `subprocess.run` refuses
  `cwd`), `test_update_conflicts.py::test_the_follow_up_of_a_conflict_runs_the_converters`
  (`git config statusline.ci` outside a git repo).

## Files
- `tests/conftest.py` — edit (compilation memo, render cache)
- `tests/test_moved_dirs.py`, `tests/test_adopt.py`, `tests/test_template.py`, `tests/test_deployment.py` — edit (shared renders)

## Done when
`uv run pytest -q` is green and under 90 s on the 16 cores at rest, with no test removed.
