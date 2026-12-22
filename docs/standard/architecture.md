<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Architecture

[The Ion standard](README.md) · [Docs](../README.md)

Which part of the code may call which.

No rule of this theme counts in the score yet.

In a terminal: `ion repo standard --theme architecture`.

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `API-CALLS` | Components never call the API directly: a typed client layer does | vue (framework) |
| `LAYERED-ARCHITECTURE` | Layers isolated: transport, domain, persistence call one way only | every repo |
| `NO-SIGNALS` | No Django signals: explicit calls instead | django (framework) |
| `SEALED-DOMAIN` | No HTTP object enters the domain layer | every repo |
| `SERVICE-LAYER` | Business processing lives in services, not in views or models | every repo |
| `THIN-MODEL` | Models describe tables, no business computation | django (framework) |
| `THIN-VIEWS` | Views only receive, check and delegate: no business logic | django (framework) |
