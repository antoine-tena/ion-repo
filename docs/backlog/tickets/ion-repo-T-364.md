# ion-repo#T-364 · Credentials under one `.secrets/` folder, caches hidden from the editor
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-10-26
- **Effort**: M · **Owner**: — · **Due**: —
- **Origin**: antoine, 26 October 2026: "all the dot folders, shouldn't they go in one folder?";
  a real repo counted 15 `.<service>/` folders at its root, each ignored by its own hand-written
  line of `.git/info/exclude`, written three different ways

- [ ] `.<service>/` becomes `.secrets/<service>/` (`token`, `config`): the skill `token`, the
  machine's global instructions (chezmoi), ion-repo's own scripts that read `.pypi/`, `.devto/`,
  `.bluesky/`; read `.secrets/<service>/` first and the old path as a fallback for a while.
- [x] `.secrets/` in the template's `.gitignore`: one tracked line protects every service,
  present and future, in every clone (today a forgotten exclude line and `git add .` commit a
  token); a matching `Read(.secrets/**)` deny in `.claude/settings.json` keeps it from agents
  (ion-score#T-19).
- [ ] `ion repo update` offers to move the existing `.<service>/` folders (untracked: moved on the
  machine, never committed), and says which files still quote the old paths.
- [x] `files.exclude` in `template/.vscode/settings.json.jinja`: `__pycache__`, `.mypy_cache`,
  `.pytest_cache`, `.ruff_cache` (and the stack's caches); ion-repo's own `.vscode/settings.json`.
- [ ] A secrets folder holds secrets only: code (scripts next to a token) and captures go to
  `scripts/` or a cache.
- [ ] ⚠ breaking: the credentials convention changes; conversion in `ion repo update`, both
  references and READMEs.

**Open question (2026-12-22, for antoine)**: the credentials half is written on
`feat/t364-secrets-folder-and-cache-exclude` (741b95be) and was not merged. Since this ticket was
opened, the convention became Bitwarden plus `.<service>/config`, and the machine's `secrets`
command only looks for `.<service>/` folders at the root: a token moved to `.secrets/<service>/`
would no longer be backed up by `secrets push` nor retired. Its conversion also takes any untracked
dot folder holding a `config` file for a service (`.bundle/config`, `.aws/config`). Either `secrets`
learns the new folder first, or the first, third, fifth and sixth boxes are dropped.
