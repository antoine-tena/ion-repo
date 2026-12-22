# ion-repo#T-144 · Checks as fast as they are precise: oxlint, TypeScript 7, ty or pyrefly, measured
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: in progress — branch feat/t144-fast-checks-measured, 2026-12-22: measured ([fast-checks.md](../../measurements/fast-checks.md)); left: the four rules in ion-score, the charter made faster; template unchanged
- **Opened**: 2026-10-18
- **Effort**: M · **Owner**: @antoine-tena · **Due**: —
- **Origin**: vision of 17 October 2026, doctrine 11 ("the fastest, at equal precision"; on the
  reference repo: ruff 0.4 s, the charter 1.1 s, mypy 22.6 s, eslint 42.3 s)

A slow check ends up not being run, and the time goes into the tools, not into ion-repo's code.
- [x] Each candidate measured on a local copy of the reference repo against the tool it would
  replace, for time and for what it finds: oxlint next to eslint (2.7 s, fewer rules, weak on Vue
  templates), TypeScript 7's native compiler for the type check, ty or pyrefly next to mypy on
  Django code.
- [ ] Each one a grid rule (ion-repo#T-123): `trial` in the template only when it finds at least what the
  old tool found on the rules it covers, `assess` otherwise; the measurement kept as its source.
- [ ] ion-repo's own rules written as ast-grep patterns where a pattern can say them; Rust only where
  a measurement shows ion-repo's code is the slow part.

## Measured on 22 December 2026
Verdicts, figures and limits in [fast-checks.md](../../measurements/fast-checks.md): oxlint, ty and
pyrefly `assess`, TypeScript 7 `trial`. No template change: TypeScript 7 needs a Vue content mapper
still in alpha, and typescript-eslint requires TypeScript below 6.1.

## Left
1. ion-score (read-only from this ticket): add the four rules below. Loaded with `load_rules`
   together with the shipped grid, `problems()` reports nothing. Set `since` to the release that
   ships them. Their measurement link answers once this file is on `main`.
2. The charter takes 8 s of CPU on the reference repo (ruff: 1 s), about half in `ast.parse` and
   `ast.walk`: parse each file once per run (`src/ion_repo/charter/repo.py`, rules of `bans.py` and
   `constants.py`), measure again, then write as ast-grep patterns the rules a pattern can say
   (tried on constant-time: same findings, same CPU, 4 threads). ion-repo#T-359 weighs ast-grep too.

## Rules to add in ion-score

`rules/code-standards/OXLINT.toml`:

```toml
id = "OXLINT"
title = "oxlint lints JavaScript and TypeScript beside or instead of ESLint"
pillar = "standards"
theme = "code-standards"
scope = { kind = "language", name = "javascript" }
level = "assess"
regime = "strict"
profiles = ["solo", "association", "company", "university", "enterprise"]
why = "A linter many times faster gets run; not yet at ESLint's precision, above all on Vue templates."
applies = ["javascript"]
detectable = "judgment"
since = "0.4.17"
switch_when = "On a measured repo it reports everything ESLint reports on the rules enforced, Vue template rules included."

[[sources]]
url = "https://github.com/antoine-tena/ion-repo/blob/main/docs/measurements/fast-checks.md"
kind = "study"
checked = 2026-12-22

[[sources]]
url = "https://oxc.rs/compatibility"
kind = "docs"
checked = 2026-12-22
```

`rules/api-typing/TYPESCRIPT-NATIVE.toml`:

```toml
id = "TYPESCRIPT-NATIVE"
title = "The native TypeScript compiler (7) does the type check"
pillar = "versions"
theme = "api-typing"
scope = { kind = "language", name = "typescript" }
level = "trial"
regime = "strict"
profiles = ["solo", "association", "company", "university", "enterprise"]
why = "The same errors, an order of magnitude sooner: a fast type check is one that gets run."
applies = ["javascript"]
detectable = "judgment"
since = "0.4.17"
switch_when = "Adopt when Vue's content mapper is stable and Nuxt's typecheck runs it, and typescript-eslint accepts TypeScript 7."

[[sources]]
url = "https://github.com/antoine-tena/ion-repo/blob/main/docs/measurements/fast-checks.md"
kind = "study"
checked = 2026-12-22

[[sources]]
url = "https://devblogs.microsoft.com/typescript/announcing-typescript-7-1/"
kind = "docs"
checked = 2026-12-22
```

`rules/api-typing/TY.toml`:

```toml
id = "TY"
title = "ty type-checks Python in mypy's place"
pillar = "standards"
theme = "api-typing"
scope = { kind = "language", name = "python" }
level = "assess"
regime = "strict"
profiles = ["solo", "association", "company", "university", "enterprise"]
why = "A checker many times faster gets run; on Django it does not yet find what mypy's plugin finds."
applies = ["python"]
detectable = "judgment"
since = "0.4.17"
switch_when = "On a measured Django repo it finds every error mypy finds, without false ones on reverse relations."

[[sources]]
url = "https://github.com/antoine-tena/ion-repo/blob/main/docs/measurements/fast-checks.md"
kind = "study"
checked = 2026-12-22

[[sources]]
url = "https://docs.astral.sh/ty/features/third-party/django/"
kind = "docs"
checked = 2026-12-22
```

`rules/api-typing/PYREFLY.toml`:

```toml
id = "PYREFLY"
title = "pyrefly type-checks Python in mypy's place"
pillar = "standards"
theme = "api-typing"
scope = { kind = "language", name = "python" }
level = "assess"
regime = "strict"
profiles = ["solo", "association", "company", "university", "enterprise"]
why = "A checker many times faster gets run; on Django it does not yet find what mypy's plugin finds."
applies = ["python"]
detectable = "judgment"
since = "0.4.17"
switch_when = "On a measured Django repo it finds every error mypy finds, without false ones on reverse relations."

[[sources]]
url = "https://github.com/antoine-tena/ion-repo/blob/main/docs/measurements/fast-checks.md"
kind = "study"
checked = 2026-12-22

[[sources]]
url = "https://pyrefly.org/en/docs/django/"
kind = "docs"
checked = 2026-12-22
```
