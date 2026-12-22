# Fix

[Docs](README.md) · before: [Score](score.md) · next: [Modernize](modernize.md)

`ion repo fix` closes the gaps that need no judgment: actions pinned by commit, images by digest,
lockfiles, a linter set up, runtimes past their end of life, and so on. It is a script: no AI, no
API key. [The Ion standard](standard/README.md) says for each rule whether it is one of them.

```console
$ ion repo fix --dry-run                  # the plan and the diff, nothing written
$ ion repo fix                            # on a branch, ion-repo/fix-<date>
$ ion repo fix --rule PINNED-ACTIONS      # one rule
```

Your working tree is never touched: the work happens in a throwaway worktree of the last commit,
and only the branch remains. Some fixes ask the network for a commit's SHA or an image's digest.

## What proves a fix

- One commit per rule, with its reason and its source, so that one can be reverted alone.
- The rule is measured again after its fix, and the whole standard with it: a fix that breaks
  another rule is undone.
- The repo's own checks (linter, types, tests) run before the first fix and after each one. A fix
  that turns them red leaves the branch and waits on one of its own, with the log.
- Checks that were missing or already red before cannot judge. The fixes are kept and marked
  `unverified`, with why: read each of those commits before merging.

The Django app of [Score](score.md), after `ion repo adopt` (22 December 2026). It has no test and
its checks were red, and the summary says so:

```console
$ ion repo fix
ion repo fix on ion-repo/fix-2026-12-22
  PYTHON-LINTER: fixed +4 (unverified: `ion-repo check --all` was red before the fix)
  IMAGES-BY-DIGEST: fixed +4 (unverified: `ion-repo check --all` was red before the fix)
  …
  score: 44 → 70 (ion repo score for what is left to judgment)
  unverified: `ion-repo check --all` was red before the fix: read each commit before merging
```

Then review the branch and merge it like any other.

## As a weekly pull request

ion-repo-bot is a GitHub workflow that runs the fixes on a schedule and keeps one pull request up
to date. The file to paste and the token it needs: [ion-repo-bot](reference.md#ion-repo-bot).
