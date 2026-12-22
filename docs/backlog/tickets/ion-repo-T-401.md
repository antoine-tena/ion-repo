# ion-repo#T-401 · Updating a family of repos, stopping only at real conflicts
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: to verify — branch feat/t182-t401-t445-fleet: done, to merge
- **Opened**: 2026-10-31
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: session bc540ab5 (kiln becomes ion-repo), 2026-10-31, by /learn:distill

`ion repo update --all` merges straight away. Moving 18 repos needed three throwaway scripts:
update each on a branch in its worktree, settle the conflicts that differ only by a name, check,
then merge, push and clean up. The middle ground is missing.
- [x] A mode that prepares every repo on its branch, reports each one (conflicts left, check), and
  merges only those that are clean, after a yes.
- [x] `frozen_repos` respected, as `--all` does.

22 December 2026: `--prepare` was already in develop (16 December) but its next run could not merge what the first had prepared, and removed the worktree while saying it was left there. Now taken up (`fleet_prepare.py`), tried on three made-up repos: a conflict settled by hand, a clean repo refused then merged, a frozen one untouched.
