# Plugins

[Docs](README.md) · before: [Charter](charter.md) · next: [Workflows](workflows.md)

ion-repo is also a catalogue of [Claude Code](https://code.claude.com/docs/en/overview) plugins.
They are optional: `ion repo score`, `ion repo fix` and the charter work without Claude Code.

```console
$ claude plugin marketplace add antoine-tena/ion-repo
$ claude plugin install repo@ion-repo
```

`ion repo install`, run outside a repo, does the same and sets up the machine. A generated repo
turns on by itself the plugins of its stack.

- `repo`: skills for the day (a branch in its own worktree, merge, release, backlog, the seven
  refactoring passes, `/repo:modernize`), hooks that keep Claude off `main` and `develop` and check
  each file it edits, a status line
- `debrief`: only the end-of-work report of `repo`, for those who keep their own git habits
  (`claude plugin install debrief@ion-repo`)
- `django`, `nuxt`: what these two stacks need
- `playwright`, `stripe`, `serena`: one MCP server each, for the repos that use it

A plugin runs its hooks on your machine: read them first, in
[`plugins/repo/hooks/`](../plugins/repo/hooks).

Every plugin and skill: [reference](reference.md#claude-code-plugins).
