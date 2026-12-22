<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Background tasks

[The Ion standard](README.md) · [Docs](../README.md)

Work done outside a request.

No rule of this theme counts in the score yet.

In a terminal: `ion repo standard --theme background-tasks`.

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `IDEMPOTENT-HANDLER` | A background handler can be replayed without harm | every repo |
| `OUT-OF-REQUEST` | Slow work (email, files, third-party calls) leaves the request | every repo |
| `RETRIES` | Retries, exponential backoff and final failure live in one place | every repo |
| `TRANSACTIONAL-OUTBOX` | External side effects go through a transactional outbox | every repo |
