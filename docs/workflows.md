# Workflows

[Docs](README.md) · before: [Plugins](plugins.md) · next: [Versions and releases](releases.md)

Three commands look alike and answer three questions:

- `ion repo check`: is what I just changed clean? Linters, types and charter, with the tests when
  you add `--tests`.
- `ion repo ci`: would the CI pass on this commit? It replays the repo's GitHub workflow on your
  machine.
- `ion repo score`: does the repo follow today's best practices?

## On GitHub

The CI of a generated repo is short: it calls ion-repo's reusable workflows, each at the exact
release the repo follows, so nothing changes until you update. They work in any repo, made by
ion-repo or not. The list, with an example to paste:
[reusable GitHub workflows](reference.md#reusable-github-workflows).

Two can be added to a repo that uses nothing else of ion-repo: `score.yml` comments on a pull
request what it changes in the score, and `bot.yml` opens the [weekly pull request of
fixes](fix.md#as-a-weekly-pull-request).

## On your machine

```console
$ ion repo ci HEAD --no-push
ion-repo ci: success
commit: 5561c99d4f1b87db4f433a2acffb26c0740443ec
jobs replayed: backend ok (unchanged since 5561c99d4f1b), charter ok (1 s), secrets-scan ok (3 s), security ok (1 s)
```

The commit is checked out apart and its jobs replayed. Without `--no-push`, the verdict goes to the
remote as a git note. This is the default for a private repo, where GitHub counts the minutes; a
public one runs on GitHub. To switch: `ion repo set ci_runner=github`. What is replayed and what is
not: [local CI replay](reference.md#local-ci-replay).
