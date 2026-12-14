# ion-repo#T-479 · `ion repo doctor` warns when the main and develop rulesets are missing
- **Type**: improvement
- **Priority**: 🟠 important
- **Status**: to verify — branch fix/t479-doctor-rulesets; plan-without-rulesets case (403 "Upgrade to GitHub") written from memory, never seen on a real free private repo
- **Opened**: 2026-12-14
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: backend none (Python CLI: `doctor`, `github`, `check`); migration no; API contract no; front none
- **Origin**: antoine, 14 December 2026: a collaborator pushed straight to `main` for 3 days on a repo with no rulesets, and nothing warned. No duplicate: only issue #34 (closed) touches rulesets.

`ion repo publish` creates the rulesets "Protection main" and "Protection develop"
(`github.MAIN_RULESET`, `github.DEVELOP_RULESET`), but nothing ever checks they are still there: a
repo made without them, adopted, transferred or edited by hand passes `ion repo doctor` silently.

- [ ] `doctor`: in the repo findings, when `gh` is logged in and the repo has a GitHub remote, a
  `WARN` finding labelled `rulesets` if one of the two names is missing from `github._ruleset_names`
  (say which), fix hint `ion repo publish` (`protect_existing` posts only the missing ones, so it is
  safe to rerun). Both present: `OK`. Never `FAIL`: a missing ruleset must not block `doctor`'s exit.
- [ ] Silent cases, no finding: `gh` missing or logged out (the `gh` finding already says it), no
  remote, the repo is not on GitHub (`--no-github`), no network.
- [ ] Private repo on a GitHub plan that does not enforce rulesets (a free private repo accepts the
  API call but does not apply them): do not claim protection. Read what the API tells
  (`GET repos/{repo}` `.owner.plan`, or the ruleset listing's `enforcement` and the 403/422 refusal,
  to be checked on a real private free repo first, never from memory), and word the finding "rulesets
  present but GitHub does not enforce them on this plan" (`WARN`). Cannot be decided from the API:
  say so in the Status line, do not guess.
- [ ] Reuse, never duplicate: move the listing out of `_ruleset_names` into a public
  `github.missing_rulesets(root, repository) -> list[str] | None` (`None` = could not know), used by
  `protect_existing` and by `doctor`. The repository name comes from `new.repository_name`.
- [ ] `ion repo check --all` (what a release runs): relay the same finding as a warning line, not a
  failure, so a release names it once; `check` without `--all` stays silent and offline (a merge
  into develop runs fast linters only).
- [ ] Docs, same branch: `ion repo doctor` and `ion repo check --all` in `docs/reference.md` and
  `.fr.md`; READMEs only if they list what `doctor` checks (`test_docs.py` fails at release otherwise).

## Files
- `src/ion_repo/github.py` — edit (`missing_rulesets`; `MAIN_RULESET_NAME`, `DEVELOP_RULESET_NAME` stay the source of truth)
- `src/ion_repo/doctor.py` — edit (`repo_findings` gets the `rulesets` finding; `Finding`, `Level.WARN` as the other warnings)
- `src/ion_repo/check.py` — edit (relay under `--all`, `check_scope.py` untouched)
- `src/ion_repo/new.py` — read (`repository_name`)
- `docs/reference.md`, `docs/reference.fr.md` — edit
- `tests/test_unites.py` — test (`repo_findings`, next to the existing doctor tests; `gh` faked as in `tests/test_npm_repo.py`)
- `tests/test_npm_repo.py` — test (`protect_existing` still posts only the missing ruleset)

## Tests to write
- Both rulesets listed: one `OK` finding, no `WARN`.
- Only "Protection main" listed: `WARN`, detail names "Protection develop", fix `ion repo publish`.
- None listed: `WARN` naming both.
- `gh` logged out, `gh` missing, no remote, API error (`missing_rulesets` returns `None`): no `rulesets`
  finding, `doctor` does not raise.
- A `WARN` alone never makes `run_doctor` raise (exit stays 0, "N point(s) to look at").
- `check --all` prints the line when a ruleset is missing and still succeeds; plain `check` makes no
  `gh` call (fake `gh` records its calls: none).

## Done when
A repo with no rulesets shows `! rulesets` with `ion repo publish` under `ion repo doctor`, run on a
copy first (a throwaway private repo of `antoine-tena`, rulesets deleted by hand, then restored by
`ion repo publish`); the tests above pass; the free-private-plan case is either handled or written
in the Status line as unverifiable. The release runs the full suite.
