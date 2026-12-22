# Score

[Docs](README.md) · before: [Getting started](getting-started.md) · next: [Fix](fix.md)

`ion repo score` measures any repo, made by ion-repo or not, against
[the Ion standard](standard/README.md). It writes nothing in the repo and calls no AI.

On a small Django app written the way it was done around 2020 (22 December 2026):

```console
$ ion repo score
  ion repo score  23/100
  methods 21  ·  standards 17  ·  readability 50  ·  versions 25
  stacks: containers, django, github-actions, python
  7 of 31 rules met
  …
    PINNED-ACTIONS  GitHub Actions and reusable workflows pinned to a full commit SHA
      why: A tag can be moved to other code at any time; a full commit SHA cannot.
      .github/workflows/deploy.yml:11
      .github/workflows/deploy.yml:12
      .github/workflows/deploy.yml:17
      fix: ion repo fix · source: https://docs.github.com/en/actions/reference/security/secure-use
```

## How to read it

- The score is the share of the rules that apply which the repo meets. Every rule weighs the same.
- A rule applies when the repo has what it speaks of: no Vue, no Vue rule. A rule with nothing to
  look at is left out, neither won nor lost.
- Each gap says why the rule holds, where the repo breaks it, a source, and what closes it: a
  script (`ion repo fix`) or judgment.
- A gap you accept is waived, with a reason and an end date: it leaves the count and stays listed
  ([waivers](charter.md#waivers)).
- A language the standard does not cover yet is named. The score then rests on the rules that hold
  everywhere: read it as such.

A score says how many of these practices a repo follows. It does not say that the code is right,
or that the product is good.

## One rule, a change, a badge

```console
$ ion repo score --rule PINNED-ACTIONS    # exit code 1 while the gap is open
$ ion repo score --against HEAD~1         # what changed since a commit
$ ion repo score --json                   # for a script
$ ion repo score --badge                  # Markdown for a README
```

`--against` answers in Markdown, ready for a pull request comment:

```console
$ ion repo score --against HEAD~1
**ion repo score: 20 → 23 (+3)**

Closed: `README`

Opened:
- `REPO-MAP`: The repo's docs hold a map of it: where each thing lives
```

## GitHub settings

Some rules are about settings no file shows: a protected default branch, secret scanning. When
`gh` is logged in with admin rights on the repo, they are read through it; otherwise the score says
that they are unknown and leaves them out. ion-repo never reads the token.

Every option: [reference](reference.md#commands).
