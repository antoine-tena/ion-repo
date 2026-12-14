# ion-repo#T-480 · `production=false`: a repo with no production keeps main at its initial commit
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-14
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: `src/ion_repo/` (`copier.yml`, `settings.py`, `github.py`, `doctor.py`, `shipping.py`), `plugins/repo/skills/release/`, `tests/`, both references; migration no; API contract no (a new `copier.yml` question, default keeps today's behaviour, not breaking)
- **Release**: —
- **Origin**: antoine, 2026-12-14: a mockup or docs repo has no production, so `main` stays the initial commit, all work lives on `develop`, no `/repo:release`. The same day a collaborator pushed straight to `main` of such a repo for three days, unseen (the missing-rulesets warning of ion-repo#T-479 now covers the unprotected case; this ticket covers the intended layout).

Today every repo is assumed to ship: `/repo:release` and `ion repo version cut|promote` merge `release/vX.Y.Z` into `main`, and the `Protection main` ruleset has an admin bypass so that merge can happen. A repo that never ships needs the opposite: `main` frozen for everyone.

Setting: `production`, boolean, **default `true`** (every existing repo unchanged, no conversion needed), set with `ion repo set production=false`, asked by `ion repo new` only for `size` ≥ small and never for `deploy=vps` (a VPS repo has a production by definition: `production=false` with `deploy=vps` is refused with the validator's message).

- [ ] **Setting**: `production` question in `copier.yml` (help: "Does this repo ship to production? No: main stays the initial commit, all work on develop"), added to `SETTABLE_KEYS`; a helper `is_production(root)` in `config.py` (reads the answers, `True` when absent) that every consumer below calls, never reading the answer itself.
- [ ] **Ruleset**: `github.py` builds `Protection main` from `production`: `true` as today; `false` = rules `deletion`, `update`, `non_fast_forward`, **no bypass actor** (nobody, admin included, moves `main`). `ion repo publish` / `protect_existing` create the right one; when `Protection main` exists but differs (a bypass actor present while `production=false`, or the reverse), publish updates it in place (`PUT repos/{repo}/rulesets/{id}`), never a second ruleset.
- [ ] **Doctor**: `production=false` adds two checks. WARN `main` when `origin/main` has more than one commit (`main has N commits beyond the initial one: work belongs on develop`, hint: move them to develop, then `ion repo publish`); WARN `rulesets` drift when the main ruleset still has its admin bypass (hint `ion repo publish`). `production=true`: nothing new. The existing missing-rulesets WARN stays as is.
- [ ] **Enforcement** (applies to every repo, `production` or not): `github.ruleset_names` lists names only, so a ruleset set to `enforcement: disabled` (or `evaluate`) passes as protected. List name and enforcement (`--jq '.[] | [.name, .enforcement]'`, ids too for the update above); doctor WARNs `rulesets` `<name> is not active` (hint `ion repo publish`, which sets it `active` in place).
- [ ] **Release**: `ion repo version cut|promote` and `ion repo release` stop at once on `production=false`: `no production: this repo has no release, its work stays on develop (ion repo set production=true to ship)`. The `/repo:release` skill (`plugins/repo/skills/release/SKILL.md`) reads that first ("Stop if no production `main`" becomes "Stop if `production=false` or no production `main`"). `/repo:merge` is unchanged (it already merges into `develop`).
- [ ] **Generated rules**: where the template tells Claude about releases (`template/.claude/rules/ion-repo/project.md.jinja`, `production.md` if it mentions `main`), one sentence when `production=false`: main is the initial commit and is never touched, no release. `ion repo update` carries it.
- [ ] **Docs**: the setting in both references (`docs/reference.md`, `.fr.md`: settings table, `doctor`, `publish`, `version`), READMEs if they list settings; `ROADMAP` untouched.

## Files
- `copier.yml`: edit, the `production` question (next to `deploy`).
- `src/ion_repo/settings.py`: edit, `SETTABLE_KEYS`.
- `src/ion_repo/config.py`: edit, `is_production`.
- `src/ion_repo/github.py`: edit, `MAIN_RULESET` becomes a function of `production`; `protect_existing` updates a drifted ruleset (the listing must also return ids).
- `src/ion_repo/doctor.py`: edit, `rulesets_findings` and the new `main` finding.
- `src/ion_repo/shipping.py`, `src/ion_repo/release.py`: edit, the early stop.
- `plugins/repo/skills/release/SKILL.md`: edit.
- `template/.claude/rules/ion-repo/project.md.jinja`: edit.
- `tests/test_doctor_rulesets.py`: extend; `tests/test_github_rulesets.py` (new); `tests/test_shipping.py`: extend; `tests/test_template.py`: extend.

## Tests (names, to write)
- `test_main_ruleset_has_admin_bypass_when_production`: the payload for `production=true` is today's, byte for byte.
- `test_main_ruleset_has_no_bypass_when_no_production`: `production=false` gives `deletion`, `update`, `non_fast_forward` and an empty or absent `bypass_actors`.
- `test_publish_updates_drifted_main_ruleset`: existing `Protection main` with a bypass and `production=false`: one `PUT`, no `POST`.
- `test_doctor_warns_main_ahead_of_initial_commit`: `production=false`, `origin/main` with 3 commits: WARN `main`, hint names develop; with 1 commit: OK.
- `test_doctor_warns_bypass_left_on_main_ruleset`: `production=false`, ruleset still bypassable: WARN `rulesets`, hint `ion repo publish`.
- `test_doctor_unchanged_when_production`: `production=true` produces exactly today's findings.
- `test_version_cut_refuses_without_production` and `test_version_promote_refuses_without_production`: exit code 1, message above, no tag, no branch created.
- `test_set_production_false_refused_with_vps`: `ion repo set production=false` on `deploy=vps` fails with the validator's message.
- `test_template_production_false_mentions_no_release`: the rendered rule has the sentence only for `production=false`; `test_plugins.py` still passes (the skill text).

- `test_doctor_warns_disabled_ruleset`: both rulesets present, `Protection develop` with `enforcement: disabled`: WARN `rulesets`, hint `ion repo publish`; `evaluate` too; all `active`: OK.

## Done when
`ion repo set production=false` on a throwaway repo, then `ion repo doctor` shows the WARNs on a repo whose `main` is ahead, `ion repo publish` (against a fake `gh`, as `test_doctor_rulesets.py` does) fixes the ruleset, and `ion repo version cut` stops with the message. The listed tests pass; the full suite runs at `version cut` only.

Open point for antoine: should `production=false` also forbid creating tags (a mockup with `v0.1` tags on `develop`)? Default here: no, tags stay free; say so if you want them blocked.
