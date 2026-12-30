---
name: upstream-pr
description: Prepare a PR for the maintainer of the repo the user forked, from a backlog ticket - a branch of their layout, a title and body written for them, shown first, opened only on the user's yes. Use to send a change, a fix or a ticket upstream.
disable-model-invocation: true
argument-hint: "[ticket ID, e.g. repo#T-95]"
---

Ticket: `$ARGUMENTS`; without it, ask which ticket (`ion repo backlog`).

The user decides, you prepare. A PR on someone else's repo is **public** and under the user's
account: it is how the maintainer judges them. Talk to the user in their language; write the PR
in the language the maintainer uses (look at their last merged PRs and commits).

## 1. Find what the maintainer expects

- The upstream remote (`git remote -v`, the project's `CLAUDE.md`), its integration branch and
  its PR conventions: `CONTRIBUTING.md`, PR template, branch prefixes, commit style of its
  last 25 commits (`git log upstream/<branch> -25 --format=%s`). Follow theirs over the
  fork's. A project file that states them (`docs/pull-request-*.md`) wins.
- Nothing stated: the fork's own habits, kept short.

## 2. The branch

- From the upstream's integration branch, up to date, never from the fork's `develop`
  (`git worktree add`, as `/repo:worktree`); the maintainer's prefix and the project's suffix.
- Only the commits of the ticket's subject, each atomic (10 files at most), cherry-picked or
  rewritten; no merge of the fork's `develop`, no fork-only structure (renamed folders, tooling
  files). A change that rests on the fork's layout: say so to the user, the PR waits or carries
  its own small version.
- The ticket's checks run on this branch, in the upstream's layout, before anything is written.

## 3. The text

The model: `references/example.md`, read before writing; copy its shape, not its words.

Title: the ticket's title, without its ID, as `type(scope): summary`, imperative, readable
alone; `!` after the type if an interface breaks.

Body, short; an empty section is left out, only **Summary** always stays:

- **Summary**: the why first (the ticket's origin, a concrete example, the issue link), then
  what changes.
- **How to review**: where to start in the diff and in what order, when the PR has more than a
  few files.
- **How to test**: the ticket's test table, commands and expected result.
- **Impact**: environment variable, API route, command, migration; what changes for those who
  use it. Always when something does.
- Screenshots when it shows; what is left out on purpose, when a reviewer would ask.

Never in it: the ticket's ID, `Session`, `Effort`, `Owner`, `Touches`, the fork's vocabulary or
paths (translate them to the upstream's), a word on how the work was organised, a secret,
real personal data.

## 4. Show, then send

Show the user the title, the body and the commit list. Open the PR only after their yes
(`gh pr create --repo <upstream> --base <branch> --head <fork-owner>:<branch>`), then give its
link. Before that, nothing is pushed to the upstream, and the branch stays on the user's fork.
