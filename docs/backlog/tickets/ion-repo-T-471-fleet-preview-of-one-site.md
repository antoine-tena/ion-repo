# ion-repo#T-471 · `ion repo preview --site <slug> --json`: the preview of one site of a fleet
- **Type**: feature
- **Priority**: 🟠 important
- **Status**: in progress — branch feat/t471-preview, since 2026-12-10; code, tests and docs done, ruff, `ion repo check`, test_sites, test_docs, test_template green; to merge, then `ion repo update` in each fleet
- **Opened**: 2026-12-10
- **Effort**: S · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: `src/ion_repo/sites.py`, `cli.py`; fleet template if needed; docs; migration no; API contract no
- **Release**: v0.4.20
- **Origin**: ion-maintain#T-11: `ion maintain propose` stops before any push, the fleet has no preview command

Run at the root of a fleet (or of one of its worktrees):

- [x] Builds the site as `pnpm build <slug>` does (a pinned core included), then uploads it as a preview of its
  Worker, never to production: `wrangler versions upload --name <slug> --preview-alias <alias>`, as the studio does
  (`backend/editor/services/publication/worker_deploy.py`). Never `wrangler deploy`.
- [x] With `--json`, exit 0 prints exactly `{"slug": "<slug>", "address": "https://…"}` on stdout; build and
  wrangler output go to stderr. Unknown site: exit 2. Build or upload failed: exit 1, one clear last line.
- [x] The alias comes from the branch's name, valid for a Cloudflare preview alias, stable for one branch.
- [x] Reads, stores and prints no token: wrangler's own login or `CLOUDFLARE_API_TOKEN` of the shell.
- [x] Both references (EN, FR); CLAUDE.md map.

Tests (fake wrangler, no network): command line without `deploy`; JSON shape; exit codes; unknown site.

## Decisions (orchestration, 2026-12-10)
A preview upload needs a Cloudflare token able to write Workers. The command handles none: the person's own
`wrangler login` or exported token. **To be confirmed** by the user, before any token is stored for it.
