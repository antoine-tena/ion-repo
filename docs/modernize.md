# Modernize

[Docs](README.md) · before: [Fix](fix.md) · next: [Update](update.md)

What a script cannot close safely needs someone who reads the code: a setting that depends on your
hosts, a query to rewrite, tests to add. `ion repo score --roadmap` turns it into a short list,
the sure gaps first, each with its places and the command that proves it closed:

```console
$ ion repo score --roadmap
  ion-repo roadmap  11 gap(s) for Claude
  Sure gaps first, then the smallest; each one +1 rule met.

  1. BARE-EXCEPT  No bare `except:`
     why: A bare except swallows KeyboardInterrupt and every bug along with the error it meant.
     library/views.py:47
     done when: ion repo score --rule BARE-EXCEPT
```

## With Claude Code

With the [`repo` plugin](plugins.md) installed, open Claude Code in the repo and type
`/repo:modernize`, or `/repo:modernize BARE-EXCEPT` for one gap. For each gap it:

1. reads the rule and opens only the places the roadmap names
2. writes tests that pin what the code does today when none runs it
3. makes the change, runs the repo's checks, then `ion repo score --rule <ID>`
4. commits that gap alone

It asks you when the answer is a decision about the product, and before it waives a place where
the rule is mistaken.

## By hand, or with another agent

The roadmap is plain text and needs no Claude: take the first item, change the code, and run its
`done when` command. It exits with 0 once the gap is closed.

A place where the rule is mistaken is dismissed for good:

```console
$ ion repo waive BARE-EXCEPT --paths library/views.py --permanent --reason "false positive: why"
```
