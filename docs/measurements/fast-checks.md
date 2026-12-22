# Faster checks, measured: oxlint, TypeScript 7, ty, pyrefly

Measured on 22 December 2026 (ion-repo#T-144). This file is the source of the four verdicts below;
the grid rules that carry them live in ion-score.

A candidate reaches `trial` only when it finds at least what the current tool finds on the rules it
covers. Speed alone never does.

| Candidate | Beside | Verdict | Why, in one line |
|---|---|---|---|
| oxlint 1.99.0 | ESLint 10.16.0 | `assess` | 104 of the 286 enforced rules are missing, 64 of them for want of Vue template linting |
| TypeScript 7.1.2 (native) | TypeScript 6.0.3 and vue-tsc 3.3.13 | `trial` | every line vue-tsc flags is flagged; `.vue` needs a content mapper still in alpha |
| ty 1.5.0 | mypy 2.4.1 with django-stubs | `assess` | finds 151 of mypy's 192 errors |
| pyrefly 1.5.3 | mypy 2.4.1 with django-stubs | `assess` | finds 147 of mypy's 192 errors |

The template does not change: see [What the template does](#what-the-template-does).

## Setting

- Code: a local copy of a Django and Nuxt application in production (about 1,330 Python files under
  mypy strict, about 1,100 `.vue` components, about 2,800 files linted). Only aggregate figures are
  kept here.
- Machine: 16 cores, 15 GB of RAM, WSL2, shared with other agents: load average from 2 to 40 over
  the runs, given with each time. The findings do not depend on it.
- django-stubs 6.1.3 for the three Python checkers (ty asks for it; mypy's 192 errors are the same
  with the version the project locks).
- Not measured: oxlint's type-aware rules (the ESLint configuration has none), mypy 2.5.0, vue-tsc
  3.4, React or Astro code.

## Times

Median of repeated runs, the two tools of a pair interleaved. Every tool that uses several threads
was held to 4 (`oxlint --threads=4`, `TY_MAX_PARALLELISM=4`, `pyrefly -j 4`, `ast-grep -j 4`,
`RAYON_NUM_THREADS=4`, `GOMAXPROCS=4`; TypeScript 7's Vue mapper is a Node process beside it);
ESLint, vue-tsc, mypy and the charter run on one. CPU is user plus system time, the figure that
moves least with the machine's load.

| Check | Wall | CPU | Peak memory | Runs, load |
|---|---|---|---|---|
| ESLint, no cache | 78 s | 116 s | 1.1 GB | 3, 3-10 |
| ESLint, warm cache, nothing changed | 2.9 s | 4.1 s | 0.3 GB | 3, 2-7 |
| oxlint, migrated configuration (with its JavaScript plugins) | 4.3 s | 9.1 s | 0.6 GB | 3, 2-10 |
| oxlint, native rules only | 0.5 s | 1.6 s | 0.2 GB | 3, 3-10 |
| ESLint left with what oxlint lacks (`eslint-plugin-oxlint`), oxlint not counted | 48 s | 80 s | 1.7 GB | 3, 2-7 |
| vue-tsc and tsc 6, five projects in a row, cold | 89 s | 143 s | 4.1 GB | 3, 2-6 |
| TypeScript 7, the same, cold | 26 s | 72 s | 2.8 GB | 3, 2-5 |
| vue-tsc, the application project, warm incremental | 21 s | 34 s | 1.7 GB | 3, 2-4 |
| TypeScript 7, the same, warm incremental | 9.8 s | 18 s | 0.8 GB | 3, 3-4 |
| mypy, no cache | 116 s | 102 s | 1.0 GB | 9, 4-39 |
| mypy, warm cache | 6.9 s | 6.6 s | 0.2 GB | 9, 15-35 |
| ty | 3.6 s | 9.7 s | 0.3 GB | 9, 14-36 |
| pyrefly | 5.5 s | 12.6 s | 0.3 GB | 9, 14-38 |
| ruff, for scale | 0.5 s | 1.0 s | under 0.1 GB | 9, 14-40 |

The Python runs shared a busy machine: mypy without cache went from 81 to 257 s of wall time and
from 77 to 163 s of CPU. Speed decides no verdict here.

Two things the table says beside the ratios: with a warm cache ESLint is already faster than oxlint
with its JavaScript plugins, and ty costs more CPU than a warm mypy.

## oxlint beside ESLint

Configuration made by the official `@oxlint/migrate` from the project's own ESLint configuration.

Of the 286 rules ESLint enforces:

| | Rules |
|---|---|
| Implemented natively by oxlint | 115 |
| Run by oxlint as a JavaScript plugin (`@stylistic`, `nuxt`) | 67 |
| Missing: reads the Vue template | 64 |
| Missing: Vue formatting rules | 27 |
| Missing: other Vue rules (`no-mutating-props`, `no-ref-as-operand`, `multi-word-component-names`…) | 10 |
| Missing: other (`no-restricted-syntax`, a nursery rule, one made redundant by strict mode) | 3 |

`no-restricted-syntax`, which carries a project's own bans, is dropped by the migration; adding
`oxlint-plugin-eslint` by hand brings it back (same findings).

**On the rules both have** (307 turned on in both, default options; ESLint ignored the code's few
`eslint-disable` lines, oxlint honoured them):

| Locations (file, line, rule) | |
|---|---|
| ESLint | 62,679 |
| oxlint | 57,552 |
| Both | 54,819 (87 % of ESLint's) |
| ESLint only | 7,860 |
| oxlint only | 2,733 |

Of the 106 rules that fired, 77 report exactly the same places. ESLint only: `sort-keys` 4,056
(the two report different places), `import/extensions` 3,013 (oxlint says nothing), `no-unused-vars`
595 (ESLint's core rule flags parameter names inside TypeScript types: its false positives), 196
others, among them real misses (`require-await`, `vue/require-default-prop`,
`explicit-module-boundary-types`).

On the untouched code ESLint reports nothing; the migrated oxlint reports 13 errors (11
`no-unsafe-optional-chaining` through a type assertion, 2 `import/no-duplicates`).

## TypeScript 7 beside the current type check

The native compiler has no `.vue` support of its own: `@vue/content-mapper` 4.0.0-alpha.16, listed
in each `tsconfig` and run by `tsc --runExternalCode`. It was wired by hand (`nuxt typecheck` still
runs vue-tsc); the router's language plugin was left out, and `checkUnknownComponents` dropped
(always on in version 4).

| Code | vue-tsc / tsc 6 | TypeScript 7 |
|---|---|---|
| Untouched | 0 errors | 111 errors |
| 19 defects seeded in two components (script, template, props, emits, slots, `v-model`) | 19 | the same 19, one more on `v-model` |
| API types mutated on purpose (298 declarations retyped or renamed) | 1,095 lines in error (709 `.vue`, 386 `.ts`) | all 1,095, and 118 more |

On `.ts` files the two agree line for line. Every extra is in a `.vue`: 106 of the 111 on untouched
code are on a `v-model` line whose component may emit a wider type than the bound variable, 5 are
unknown DOM attributes. Adopting it means fixing those first.

## ty and pyrefly beside mypy

pyrefly's configuration was written by `pyrefly init` from the mypy one; ty runs its defaults on the
same folders.

**On a real backlog**: the commit of the project that introduced mypy, 192 errors on three apps.
Matched by statement.

| | ty | pyrefly |
|---|---|---|
| Of mypy's 192, found | 151 | 147 |
| Missed | 41 | 45 |
| Errors where mypy says nothing | 55 | 76 |

The misses are mostly what the django-stubs mypy plugin knows (lookup and field types, unknown model
attributes) and `Optional` attribute access.

**23 Django mistakes seeded** in a small app (and one correct reverse-relation access): mypy finds
20, pyrefly 14, ty 13 and also flags the correct access. Neither sees an unknown field name in
`filter`, `create`, the constructor, `order_by` or `values_list`, nor the type of a `values()` row.

**On the current code**, which mypy passes: ty reports 201 errors and 91 warnings, pyrefly 1,084 and
101. They were not reviewed one by one. Identified false positives: reverse relations across modules
(64 for ty, 154 for pyrefly), `<foreign key>_id` attributes across modules (most of the rest of
pyrefly's missing attributes), an API library's request-parameter helpers (`Form`, `File`, `Query`)
read as not callable (69 each). Part of pyrefly's count comes from the strictness carried over from the mypy settings.

## What the template does

Nothing changes.

- Lint and Python: `assess`.
- TypeScript 7 finds at least what the current check finds, but the step is not clear enough to
  impose: the Vue mapper is in alpha, Nuxt does not drive it, and typescript-eslint requires
  TypeScript below 6.1, so TypeScript 7 could only sit beside TypeScript 6, never replace it. React,
  Tauri and Next projects were not measured.

## ion-repo's own checks

Doctrine 11 asks for Rust of our own only where a measurement shows our code is the slow part.

- The charter on the same code takes 8 s of CPU (3 runs, load 11-14), eight times ruff. So our code is
  a slow part.
- A profile puts about half of that in `ast.parse` and `ast.walk`: 6,360 parses for about 2,000
  Python files, each rule reading the trees again.
- One rule, the constant-time comparison, written as an ast-grep pattern finds the same 6 places
  (migrations excluded, as the charter does): 0.3 s of wall time against 1.2 s, for the same 1.2 s
  of CPU, each as a whole process. It gains threads, not less work.

So: parse each file once per run first, then weigh ast-grep for the rules a pattern can say. No Rust.

## Versions and Django or Vue support, as published

- oxlint: script blocks of `.vue` files only, no template linting
  (<https://oxc.rs/compatibility>).
- TypeScript 7.1: content mappers (<https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/>);
  the Vue one (<https://github.com/vuejs/language-tools/tree/master/packages/content-mapper>).
- ty: built-in Django support needs django-stubs 6.1.3; no reverse relations, no field names in
  queries (<https://docs.astral.sh/ty/features/third-party/django/>).
- pyrefly: built-in Django support, reverse relations across modules announced for 1.6.0
  (<https://pyrefly.org/en/docs/django/>).
