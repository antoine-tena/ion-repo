<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Tests

[The Ion standard](README.md) · [Docs](../README.md)

What proves that a change is safe.

In a terminal: `ion repo standard --theme tests`.

## Scored

### TESTS-IN-CI

The CI runs the tests.

Tests that do not run on each change stop proving anything.

- Applies to: every repo
- Found: by a script
- Closed: `ion repo fix --rule TESTS-IN-CI`
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)
- Source: <https://docs.pytest.org/en/stable/> (docs, checked 2026-10-20)

### TESTS-PRESENT

The repo has automated tests.

Without tests no change, by a person or an agent, can be shown to be safe.

- Applies to: every repo
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.pytest.org/en/stable/> (docs, checked 2026-10-20)
- Source: <https://github.com/ossf/scorecard/blob/main/docs/checks.md> (advisory, checked 2026-10-20)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `API-FUZZING` | The API fuzzed from its OpenAPI contract | every repo |
| `CLOCK` | Tests freeze time instead of reading the real clock | every repo |
| `E2E-JOURNEYS` | Critical user journeys have an end-to-end browser test | every repo |
| `MUTATION-TESTS` | Critical modules pass mutation testing on a schedule | every repo |
| `NO-NETWORK` | No test makes a real network call | every repo |
| `PERMISSION-TESTS` | Each protected route has a test of the refusal | every repo |
| `PROPERTY-TESTS` | Computations with invariants get property-based tests | every repo |
| `REGRESSION-TEST` | Each bug fix comes with the test that would have caught it | every repo |
