# ion-repo#T-182 · `ion repo status` in half a second
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: to verify — branch feat/t182-t401-t445-fleet: the four boxes are done, the half second is not shown
- **Opened**: 2026-10-24
- **Effort**: S · **Owner**: — · **Due**: —
- **Origin**: same measurement as ion-repo#T-180, 24 October 2026

`ion repo status` takes 1.9 s over 10 repos:
- [x] 0.36 s to import copier, which `status` never uses: it comes through
  `fleet → adopted → adopted_names → migrations`, which imports it at the top (so does
  `frozen.py`). Imported inside the functions that render; ion-repo#T-178's note that copier is only
  imported by the commands that need it is not true for this path.
- [x] 0.42 s for `git ls-remote` in `versions.latest_release`, run before the local work: run it
  alongside.
- [x] ~0.5 s of 23 git calls made one repo after the other: a thread per repo.
- [x] `ion repo update --all` and the other fleet commands get the same import fix for free.

22 December 2026: boxes 1 to 3 were already in develop (16 December), now held by tests (`tests/test_fleet_status.py`); one git call per repo instead of two. Measured on 19 repos, load average about 30, medians of 9 interleaved runs: 3.86 s before 16 December, 2.50 s on develop, 2.50 s on the branch (CPU 2.36, 1.74, 1.51 s). Under that load `import ion_repo.cli` alone takes 0.91 s and `git ls-remote` 1.03 s: time it again on an idle machine before claiming the title. Part of the import is `stack.py` loading all of `ion_score.fixers` for one constant.
