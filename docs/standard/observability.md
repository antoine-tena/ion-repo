<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Observability

[The Ion standard](README.md) · [Docs](../README.md)

How you learn that production is unwell.

No rule of this theme counts in the score yet.

In a terminal: `ion repo standard --theme observability`.

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `ALERT-ON-SYMPTOMS` | Alerts on what users suffer (errors, latency), not on causes | every repo |
| `OPENTELEMETRY` | Distributed traces with W3C trace context, from the front to the database | opentelemetry (tool) |
| `REQUEST-ID` | Each request carries an ID found in every log line and response | every repo |
| `SLO` | Each critical journey has a service level objective and an error budget | every repo |
