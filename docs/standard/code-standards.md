<!-- drawn by scripts/standard_pages.py from ion-score's rule files: do not edit -->
# Code standards

[The Ion standard](README.md) · [Docs](../README.md)

Linters, naming, and the habits that hide bugs.

In a terminal: `ion repo standard --theme code-standards`.

## Scored

### BARE-EXCEPT

No bare `except:`.

A bare except swallows KeyboardInterrupt and every bug along with the error it meant.

- Applies to: python (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.astral.sh/ruff/rules/bare-except/> (docs, checked 2026-10-20)
- Source: <https://peps.python.org/pep-0008/> (docs, checked 2026-10-20)

### JS-LINTER

A JavaScript or TypeScript linter is configured.

A linter catches the bugs reviewers miss, every time, for free.

- Applies to: javascript (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://eslint.org/docs/latest/use/getting-started> (docs, checked 2026-10-20)

### NAIVE-DATETIMES

No naive `datetime.now()` or `utcnow()`.

A date without its time zone is read differently by each server; `utcnow()` is deprecated since Python 3.12.

- Applies to: python (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.python.org/3/library/datetime.html> (docs, checked 2026-10-20)

### NOQA-CODES

Each `# noqa` names the rule it silences.

A blanket noqa hides every future error on its line, not only the one it was for.

- Applies to: python (language)
- Found: by a script
- Closed: by judgment: a person, or Claude Code with `/repo:modernize`
- Source: <https://docs.astral.sh/ruff/rules/blanket-noqa/> (docs, checked 2026-10-20)

### PYTHON-LINTER

A Python linter is configured.

A linter catches the bugs reviewers miss, every time, for free.

- Applies to: python (language)
- Found: by a script
- Closed: `ion repo fix --rule PYTHON-LINTER`
- Source: <https://docs.astral.sh/ruff/linter/> (docs, checked 2026-10-20)

## On trial, shown but not scored

### DEAD-CODE

No dead code: what nothing calls is removed, the removal proven.

Dead code is read, typed, tested and migrated for nothing, and misleads whoever reads it next, Claude included.

- Applies to: every repo
- Found: by a script that flags places, each one confirmed by a reader
- Closed: `ion repo fix --rule DEAD-CODE`
- Source: <https://github.com/jendrikseipp/vulture> (docs, checked 2026-10-21)
- Source: <https://knip.dev/features/auto-fix> (docs, checked 2026-10-21)

## Drafts, not scored

| Rule | What it asks | Applies to |
|---|---|---|
| `ASYNC-AWAIT` | async/await with try/catch; no .then().catch() chains | typescript (language) |
| `BOOLEANS` | Booleans are prefixed (is, has, should, can) | every repo |
| `CASE` | Each kind of symbol has its case (modules, classes, components) | every repo |
| `DOMAIN-VOCABULARY` | The code speaks the domain's vocabulary, one word per notion | every repo |
| `EXPLICIT-IMPORTS` | Project components imported explicitly, not resolved by magic | nuxt (framework) |
| `FILE-SIZE` | Files stay under a size budget that only goes down | every repo |
| `FUNCTION-SIZE` | A function does one thing, in a few dozen lines at most | every repo |
| `GENERIC-NAMES` | No generic names (data, res, tmp, info, obj…) | every repo |
| `MODERN-PYTHON` | Modern Python syntax (PEP 695 generics, match, type statements) | python (language) |
| `MODERN-VUE` | Current Vue and Nuxt APIs (defineModel, useFetch with a key) | vue (framework) |
| `NO-MAGIC-VALUES` | No business literal in the code: named constants or enums | every repo |
| `ONE-CLASS` | One class per file, a few small helpers aside | every repo |
| `RETURN-VALUES` | A function returning several values returns a frozen dataclass | python (language) |
