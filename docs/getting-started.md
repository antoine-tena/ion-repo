# Getting started

[Docs](README.md) · next: [Score](score.md)

## Try it on a repo you have

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and git, nothing to install,
nothing written in your repo, no account and no token:

```console
$ cd my-repo
$ uvx --from git+https://github.com/antoine-tena/ion-repo ion-repo score
```

It gives a score out of 100 and, for each gap, the reason, the place, a source and what closes it:
[Score](score.md) reads it with you. The Ion standard covers Python, Django, TypeScript,
JavaScript, Vue, containers and GitHub Actions best; for another language the score says that it
rests on the rules that hold everywhere.

## Install

```console
$ uv tool install ion-sh       # the `ion` command
$ ion add repo                 # ion-repo, at its latest release on GitHub
$ ion repo score
```

Or ion-repo alone, from the tag of a [release](https://github.com/antoine-tena/ion-repo/releases):

```console
$ uv tool install "git+https://github.com/antoine-tena/ion-repo@v0.4.15"
$ ion-repo score
```

The two commands are the same program: `ion repo score` is `ion-repo score` typed through `ion`.
Give a tag when you install this way: `ion-repo new`, `adopt` and `update` refuse to run from a
commit that is not a release. It needs Python 3.14, which uv downloads, and runs on Linux, macOS
and Windows through WSL. ion-repo itself is on no package index.

pnpm (JavaScript fronts), podman (containers) and gh (GitHub) are needed only by the repos that
use them. `ion repo doctor` says what your machine lacks and gives the command that fixes it.

## Bring that repo up to grade

On a branch, from a clean tree:

```console
$ git switch -c chore/adopt
$ ion repo adopt               # the CI, hooks, rules and instructions the repo lacks
$ git add -A && git commit -m "chore: adopt ion-repo"
$ ion repo fix                 # what a script can close, on a branch of its own
$ ion repo score --roadmap     # what is left to judgment
```

`ion repo adopt` never overwrites a file: those you have are listed as yours and stay yours. Then:

- [Fix](fix.md) says what the script does and how each commit is proven
- [Modernize](modernize.md) works through the rest
- [Update](update.md) keeps the repo current afterwards

You can stop after `score` or `fix`: neither needs `adopt`, and neither uses an AI.

## Start a repo

```console
$ ion repo new my-app --no-github
```

Three questions: what you build, how big, the team's language. You get the code, its tests,
linters, CI, git hooks and the instructions Claude Code reads first, with a first commit on `main`
and `develop` checked out. Without `--no-github`, ion-repo also creates a private GitHub repo and
protects its branches.

To answer in the command instead:

```console
$ ion repo new my-tool --type cli --size small --language en --no-github --defaults
$ cd my-tool
$ ion repo check --all --tests
```

The last one runs the linters, the type checks, the tests and the [charter](charter.md). The types,
sizes and stacks are in the [reference](reference.md#recommended-stack); Django and Nuxt are the
complete ones.
