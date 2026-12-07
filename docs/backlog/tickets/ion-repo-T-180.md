# ion-repo#T-180 · The test suite renders each set of answers once, and copier stops asking git per file
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t180-test-suite-renders-each-set, since 2026-12-07
- **Opened**: 2026-10-24
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: no backend; migration no; API contract no; tests/
- **Origin**: antoine, 24 October 2026: how to make kiln much faster without changing a single
  feature?

Measured that day on 16 cores: `uv run pytest -q` takes 56 s, every `kiln version cut` waits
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
- [ ] First, the biggest gain for the least code: `jinja2.Environment.compile` memoized in
  `tests/conftest.py` for the whole worker, keyed by source, name, file name and the environment's
  syntax options and extensions. Tests only: ion-repo itself keeps Jinja as it is.
- [ ] A render cache for the session, keyed by template, `vcs_ref` and answers: each set is
  rendered once, then copied into the test's `tmp_path` (the tests that edit the render keep
  their own copy). 59 renders saved, about a quarter of the render time.
- [ ] Tests that only read the default render share one, per module.
- [ ] Upstream fix in copier: `Worker._sync_git_index_executable_bit` (`copier/_main.py`, 9.18.2)
  runs `git config --type=bool --get core.fileMode` once per rendered file, 62 times per render (132 on 7 December);
  read once per worker. Measured: 1.01 s → 0.84 s per render (−17 %), which `kiln new` and
  `kiln update` gain too. A pull request to copier, then the version bumped here.
- [ ] Suite time before and after written in the merge commit.

## Files
- `tests/conftest.py` — edit (compilation memo, render cache)
- `tests/test_moved_dirs.py`, `tests/test_adopt.py`, `tests/test_template.py`, `tests/test_deployment.py` — edit (shared renders)

## Done when
`uv run pytest -q` is green and under 90 s on the 16 cores at rest, with no test removed.
