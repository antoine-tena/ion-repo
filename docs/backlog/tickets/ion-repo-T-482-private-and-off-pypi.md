# ion-repo#T-482 · ion-repo goes private and off PyPI without breaking a repo's CI
- **Type**: task
- **Priority**: 🟠 important
- **Status**: in progress — branch chore/t482-private, since 2026-12-16 (Sonnet; the CI strategy and the visibility switch wait for antoine, see Inventory)
- **Opened**: 2026-12-16
- **Effort**: L · **Owner**: — · **Due**: —
- **Session**: claude opus low · agy gemini-4-neon low, chore/t482-private
- **Touches**: `.github/`, `actions/`, `template/`, `src/ion_repo/`, `plugins/repo/`, both references, READMEs; migration no; API contract no; front —
- **Origin**: antoine, 16 December 2026: never publish ion-repo on PyPI again, make the repository private (ion-design too: already private, never on PyPI)

Done on 16 December 2026: the `pypi` workflow is disabled on GitHub (`gh workflow disable pypi.yml`),
so no tag publishes anything, GitHub Release and Homebrew formula included. ion-repo is still public:
antoine chose to repair the CI first.

A private personal repository shares its reusable workflows with his other private repositories only
(once allowed in its Actions settings): public repositories and organisations cannot call them.
Calling them today: annway, sweep, learnagement, ion-score, ion-repo-rehearsal (public), studio,
fleet (`emberstudio-fr`), and private personal repositories. Copying the workflows is not enough:
`charter.yml` also checks ion-repo out, without a token, for its actions and the `charter` command.

- [x] List every repository (below; the per-kind choice is antoine's: not settled) that calls a workflow or action of ion-repo (the list above is from the
  local clones only) and settle, per kind (public, organisation, private personal), how its CI gets
  the checks: files and engine carried by the repository, a token, or local CI. antoine decides if
  it takes a secret in a repository or a new public repository.
- [ ] `template/` and `ion repo update` convert generated and adopted repositories to it.
- [x] Every anonymous read (code side; the CI side is the open decision) of ion-repo works while private or goes: template clone, tool install and
  upgrade (`versions.py`, sources `pypi`, `homebrew`, `git`), adopted repos' raw workflow fetch,
  plugin marketplace, `ion add`, ion-repo-rehearsal's end-to-end tests.
- [x] PyPI and Homebrew removed: `pypi.yml` (the GitHub Release job kept, the workflow enabled
  again only once nothing in it publishes), `scripts/homebrew_formula.py`, install lines in the
  READMEs and references, the public channel of `versions.py`, `shipping.py`'s messages.
- [ ] Public showcase settled (Scorecard, contributing files, kiln-bot, ion-repo#T-03).
- [ ] Last, after antoine's yes: Actions access opened to his repositories, then visibility private.
  It erases the stars and watchers for good; the forks stay public under MIT.
- [ ] "Open or closed" in `~/code/Ion/CLAUDE.md` says ion-repo is private.

## Inventory (2026-12-16, from the local clones, visibility from `gh repo view`)

Callers of ion-repo's reusable workflows (`antoine-tena/ion-repo/.github/workflows/*@sha`), 25 repositories:
- **Private personal** (21): LoopSports, Vauxgueurs-site, annski, cinematch, ion, ion-count, ion-deal,
  ion-desk, ion-hire, ion-host, ion-launch, ion-learn, ion-maintain, ion-measure, ion-media,
  ion-render, ion-rescue, ion-secure, ion-sell, ion-show, ion-words. Can call them once Actions access is opened.
- **Public personal** (2): ion-score, learnagement (also `pr-report.yml`). Cannot call a private repository's workflows.
- **Organisation `emberstudio-fr`, private** (2): fleet, studio. Cannot either.
- Not callers: annway, sweep, ion-repo-rehearsal (public, frozen, no workflow of ion-repo).
- Every caller also gets `charter.yml`'s anonymous second checkout of ion-repo and `actions/charter/action.yml`'s
  `uv tool install git+https://github.com/antoine-tena/ion-repo@REF`: both fail on a private repository
  whatever the kind, since the caller's `github.token` cannot read another repository.

Reads of ion-repo from this machine, with the repository private: `git ls-remote`/clone/`uv tool install git+https://…`
work through the `gh auth git-credential` helper (checked on another private repository); `raw.githubusercontent.com`
does not (adopted workflow fetch and the session hook's changelog now go through `gh api` first).
Not touched here (other repositories): `ion` (`ion add repo`, `ion outdated`: source of ion-repo must be git, not PyPI),
`homebrew-ion` (formula removal, archive the repo), the `pypi` environment and secrets `KERAMOS_PYPI_TOKEN`,
`HOMEBREW_TAP_KEY` in GitHub (retire them), `ion-repo-rehearsal`'s template source.

## Files
- `.github/workflows/charter.yml`, `actions/charter/` — edit
- `.github/workflows/pypi.yml` — edit
- `template/.github/workflows/ci.yml.jinja` — edit (the calls to ion-repo)
- `src/ion_repo/versions.py`, `template.py`, `adopted.py`, `shipping.py` — edit
- `tests/test_template.py`, `test_tool_update.py`, `test_homebrew.py`, `test_e2e.py`, `test_docs.py` — test

## Done when
The full tests pass; on each kind of repository, a CI run is green on a branch with ion-repo already
unreachable anonymously; `ion repo update` and the tool's upgrade work from this machine with the
repository private; nothing in the repository can publish to PyPI.
