# Update

[Docs](README.md) · before: [Modernize](modernize.md) · next: [Charter](charter.md)

A repo created by `ion repo new` or brought in by `ion repo adopt` follows ion-repo's releases. The
tool first, then the repo:

```console
$ ion upgrade repo             # the tool, installed with `ion add repo`
$ ion repo update --rehearse   # on a throwaway clone: the repo is not touched
$ ion repo update              # for real, on a branch
```

The update, in order:

1. replays the template, merging its changes with yours; a conflict is marked in the file
2. converts what a release renamed
3. takes the compatible upgrades of your dependencies
4. runs the checks, and stops there: you read the diff and commit

It says what is new in each release it crosses, breaking changes first.

```console
$ ion repo update --no-deps       # the template alone
$ ion repo update --major         # major versions of the dependencies too
```

## What it never writes

- The files `ion repo adopt` found in your repo: they are listed under `kept` in
  `.copier-answers.yml`.
- A generated file you froze: `ion repo waive .editorconfig --reason "our editors need other
  settings"`. The update then shows what changed on ion-repo's side, for you to take or leave.

## Changing your mind

The answers given at the start can change later, on a branch, through the same merge:

```console
$ ion repo set                    # every setting and its value
$ ion repo set size=medium
```

Security updates between two releases come from Dependabot, which generated repos set up. Several
repos at once, and what is held back on purpose: [reference](reference.md#dependency-updates).
