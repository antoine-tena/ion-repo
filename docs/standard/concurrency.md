<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Concurrency

[The Ion standard](README.md) · [Docs](../README.md)

Two things happening at the same time.

No rule of this theme counts in the score yet.

In a terminal: `ion repo standard --theme concurrency`.

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `ATOMIC-INCREMENTS` | Increments are done by the database (F expressions), not read then written | django (framework) |
| `LOCKS` | Counters, payments, balances and seats use pessimistic locks | every repo |
