<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Performance

[The Ion standard](README.md) · [Docs](../README.md)

Queries, page weight and response times.

No rule of this theme counts in the score yet.

In a terminal: `ion repo standard --theme performance`.

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `API-LATENCY` | A latency budget per read route (p95), slower routes justified | every repo |
| `CORE-WEB-VITALS` | Core Web Vitals budgets at the 75th percentile, on mobile | every repo |
| `JS-BUDGET` | A JavaScript budget per page, checked at build time | every repo |
| `MODERN-IMAGES` | Images in AVIF or WebP, sized, lazy below the fold | every repo |
