# Charter

[Docs](README.md) · before: [Update](update.md) · next: [Plugins](plugins.md)

[The Ion standard](standard/README.md) says how a good repo is set up. The charter holds the rules
of *your* repo while people and agents write code in it: banned tools and calls, file sizes,
personal data in logs. It is one file, `charter.toml`, and one command:

```console
$ charter
Checked rules of the charter: no violation, no ratchet exceeded.
```

In a repo made by ion-repo it runs after each edit by Claude Code (on that file alone), before each
commit and in CI.

## Three kinds of rules

- A ban holds everywhere: `print()` in the application, `pip` in a script.
- A ratchet is a debt that may only go down: today's count is the ceiling. An old repo starts from
  what it has, not from zero.
- A floor may only go up: test coverage.

From a generated `charter.toml`:

```toml
[bans.logging]
id = "LOGGING"
files = ["backend/*.py", "backend/**/*.py"]

[ratchets.file-size]
id = "FILE-SIZE"
files = ["backend/*.py", "backend/**/*.py"]
suffixes = [".py", ".ts", ".tsx", ".vue", ".astro", ".css", ".mjs"]
budget = 0
```

```console
$ charter --detail          # today's value of each ratchet and floor
$ charter --unverified      # the written rules no check enforces: they are for the review
```

Your own rule is a Python module listed under `local_rules`. The list of the built-in ones:
[charter engine](reference.md#charter-engine).

## Waivers

A rule that does not fit is waived in the open, never worked around:

```console
$ ion repo waive REPO-MAP --reason "the README covers this small app"
REPO-MAP waived until 2026-12-29 (waivers.toml, to commit).
```

The first waiver lasts a week; each renewal lasts longer, up to six months. `--paths` limits it to
some files, `--permanent` removes the end date, and `ion repo waive` alone lists them. They live in
`waivers.toml`, shown at each run; one that has expired makes the charter fail. The same file
waives a rule of the Ion standard for `ion repo score`.
