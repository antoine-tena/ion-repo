# ion-repo#T-354 · Fast CI: the generated test suites in parallel
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo — on 2026-12-22 (feat/t458-t354-ci-progress) nothing is left out of the replay; left: the measure on the reference repo (a long full run, worthless on a shared machine) and TE19 (ion-score)
- **Opened**: 2026-10-26
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: antoine's answers of 26 October 2026 (Q85: "CI is always the longest, but it matters a
  lot: as complete and fast as possible"; Q112: the reference repo's `ion repo ci`, 25 min 59 s of
  which pytest 1,497 s), decision 33

- [x] The job's duration in `ion repo ci`'s verdict; the Django template's tests with a fast password
  hasher and emails in memory (feat/t354-fast-ci-parallel-tests, 2026-12-22).
- [x] pytest-xdist in the Django template's dev group, not turned on: on 7 December 2026, a generated
  project of 141 tests took 1.4 to 2.7 s in one process, 5.7 to 8.5 s with `-n 4`; on 22 December,
  153 tests, 14.5 s against 19 s. Starting workers costs more than a new project's suite: the
  comment beside `addopts` says when to add `-n auto --dist worksteal`.
- [ ] TE19 `PARALLEL-TESTS` promoted, judged only on a suite long enough to gain (ion-score).
- [ ] Measured on a copy of the reference repo, before and after.
- [x] What `ion repo ci` does not replay yet, said on 26 October: the end-to-end job (its own
  services, replayed since 29 November), the `infra` workflow (replayed already) and `sbom`
  (feat/t458-t354-ci-progress, 2026-12-22: informative as on GitHub).
