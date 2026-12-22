<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Operations

[The Ion standard](README.md) · [Docs](../README.md)

Deployments, backups and restarts.

In a terminal: `ion repo standard --theme operations`.

## Scored

### HEALTH-PROBES

Containers declare a health check.

An orchestrator can only restart what it knows is unhealthy.

- Applies to: containers (tool)
- Found: by a script that flags places, each one confirmed by a reader
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.docker.com/reference/dockerfile/> (docs, checked 2026-10-20)
- Source: <https://docs.docker.com/reference/compose-file/services/> (docs, checked 2026-10-20)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `ASYNC-HEALTH` | The asynchronous chain has its own health probe | every repo |
| `FEATURE-FLAGS` | A risky feature ships off behind a flag, then is turned on | every repo |
| `REVERSIBLE-DEPLOYMENT` | Every deployment is undone in one command, without data loss | every repo |
| `TESTED-BACKUPS` | Backups are restored on a schedule, the restore is tested | every repo |
| `TESTED-SELF-HEALING` | Known failures restart or recover by script, and the script is tested | every repo |
