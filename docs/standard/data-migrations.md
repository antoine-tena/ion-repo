<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Data and migrations

[The Ion standard](README.md) · [Docs](../README.md)

The database schema and how it changes.

In a terminal: `ion repo standard --theme data-migrations`.

## Scored

### MIGRATIONS

Each Django app with models has its migrations committed.

A model without its migration breaks the next deployment, not the current one.

- Applies to: django (framework)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.djangoproject.com/en/stable/topics/migrations/> (docs, checked 2026-10-20)

## On trial, shown but not scored

### MODEL-TRACED

A committed trained model carries a manifest that ties it to its code and metrics.

Weights committed without the hash of the code that trained them go stale silently: the code changes, the model no longer matches it, and no check lowers its metrics.

- Applies to: every repo
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://research.google/pubs/the-ml-test-score-a-rubric-for-ml-production-readiness-and-technical-debt-reduction/> (study, checked 2026-10-24)
- Source: <https://papers.nips.cc/paper_files/paper/2015/hash/86df7dcfd896fcaf2674f757a2463eba-Abstract.html> (study, checked 2026-10-24)
- Source: <https://dvc.org/doc/start/data-pipelines/data-pipelines> (docs, checked 2026-10-24)
- Source: <https://huggingface.co/docs/hub/model-cards> (docs, checked 2026-10-24)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `COMMON-FIELDS` | Timestamped models share one base (created, updated) | django (framework) |
| `INDEXES` | Fields often filtered, sorted or deduplicated together have an index | postgresql (tool) |
| `TRANSACTIONS` | Writes touching several rows or tables are wrapped in a transaction | every repo |
