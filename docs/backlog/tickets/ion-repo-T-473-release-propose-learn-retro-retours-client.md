# ion-repo#T-473 · `/repo:release` offers `/learn:retro` at a site's first production release; client feedback as `Origin: client` tickets
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: blocked — waiting for ion-learn#T-13 (the `/learn:retro` skill)
- **Opened**: 2026-12-10
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet low · agy gemini-4-hydrogen low
- **Touches**: plugins/repo/skills/release/, plugins/repo/skills/backlog/, template/docs/backlog/; migration no; API contract no; front —
- **Release**: v0.4.18
- **Origin**: note `~/code/Ion/bilan-livraison-idee.md`, decisions taken 2026-12-10

The review of a delivered site (`/learn:retro`, ion-learn#T-13) must depend neither on the user
remembering to run it, nor on a session remembering what the client said.

- [ ] `plugins/repo/skills/release/SKILL.md`, after step 9: when the release is the first one in
  production (`v0.1.0`, no previous tag) and the repo is a client site (a `dossier/` folder, laid
  by `ion deal new`), offer `/learn:retro` if the `learn` plugin is installed
  (`claude plugin list`). One line, no extra step for other repos.
- [ ] Client feedback: every piece of feedback given during the build becomes a ticket of the site
  whose **Origin** starts with `client` (`- **Origin**: client — YYYY-MM-DD, <role, no name>`).
  Say so in `template/docs/backlog/how-to.md.jinja` (the **Origin** line) and in
  `plugins/repo/skills/backlog/SKILL.md`; `ion repo update` carries it to every repo.
- [ ] No personal data of the client in the Origin line: a role (« la gérante »), never a name or
  an email.

## Files
- `plugins/repo/skills/release/SKILL.md` — edit (after step 9)
- `plugins/repo/skills/backlog/SKILL.md` — edit (Origin line)
- `template/docs/backlog/how-to.md.jinja` — edit (Origin line)
- `~/code/Ion/deal/ion-deal/backend/ion_deal/dossier_files.py` — source of truth (`SITE_DOSSIER_FOLDER`)

## Done when
The release skill offers the review only at the first production release of a repo holding
`dossier/`; `ion repo update` on a witness repo lays the `Origin: client` convention in its
`how-to.md`.
