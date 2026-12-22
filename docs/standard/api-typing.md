<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Typing and API contracts

[The Ion standard](README.md) · [Docs](../README.md)

Static types, and the contract between two sides.

In a terminal: `ion repo standard --theme api-typing`.

## Scored

### NO-ANY

No explicit any: unknown, then narrowing.

Each `any` switches the type checker off where it is needed most.

- Applies to: typescript (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://www.typescriptlang.org/tsconfig/> (docs, checked 2026-10-20)

### STRICT-TS

TypeScript strict everywhere.

Strict mode turns a whole class of runtime errors into compile errors.

- Applies to: typescript (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://www.typescriptlang.org/tsconfig/> (docs, checked 2026-10-20)

### STRICT-TYPING

A Python type checker runs in strict mode.

Types are the cheapest proof: a wrong call fails before the tests run.

- Applies to: python (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://mypy.readthedocs.io/en/stable/> (docs, checked 2026-10-20)

### TS-EXPECT-ERROR

`@ts-expect-error` rather than `@ts-ignore`.

`@ts-expect-error` fails once the error is gone, so the silence never outlives its reason.

- Applies to: typescript (language)
- Found: by a script
- Closed: `ion repo fix --rule TS-EXPECT-ERROR`
- Source: <https://www.typescriptlang.org/docs/handbook/release-notes/typescript-3-9.html> (docs, checked 2026-10-20)

### TYPE-IGNORE-CODES

Each `# type: ignore` names its error code.

A bare ignore hides every type error on its line, including the next one.

- Applies to: python (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.astral.sh/ruff/rules/blanket-type-ignore/> (docs, checked 2026-10-20)
- Source: <https://mypy.readthedocs.io/en/stable/error_codes.html> (docs, checked 2026-10-20)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `CONTRACT-DRIFT` | CI fails when the back's schema changes without the front's types | every repo |
| `DEPRECATION-HEADERS` | Deprecated routes and fields announce it (Deprecation, Sunset) | every repo |
| `FROZEN-CONTRACT` | A production endpoint's signature never changes: a new version instead | every repo |
| `IDEMPOTENCY` | Every mutation accepts an idempotency key | every repo |
| `OPENAPI-IN-REPO` | The OpenAPI schema is generated from the code and versioned | every repo |
| `PAGINATION` | Unbounded lists are paginated, with a maximum page size | every repo |
| `TYPED-API` | API endpoints on typed routers, inputs and outputs described by schemas | django-ninja (framework) |
