# ion-repo#T-459 · Playwright MCP in its own plugin, off by default
- **Type**: improvement
- **Priority**: 🟠 high
- **Status**: to verify — merged 3c30ce3; `ps` in a fresh annski session (no `@playwright/mcp`, no chromium). annski keeps its settings.json, so the plugin is absent there (not listed = off).
- **Opened**: 2026-12-01
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: no backend; migration no; API contract no; plugins/nuxt, new plugins/playwright, template/.claude/settings.json.jinja, docs
- **Release**: —
- **Origin**: measured on 2026-12-01 in annski and studio

The Playwright MCP of `plugins/nuxt/.mcp.json` (`scripts/playwright-mcp.sh`, `@playwright/mcp`
0.0.83) starts in every session of a Nuxt repo, browser used or not: npm exec plus node cost
about 200-300 MB per session, then a Chromium of about 1.4 GB RSS stays open. Only the visual
audit needs it.

- [x] New plugin `playwright@ion-repo` (`plugins/playwright/`: `.claude-plugin/plugin.json`,
  `.mcp.json`, `scripts/playwright-mcp.sh` moved, same version 0.0.83), listed in
  `.claude-plugin/marketplace.json`.
- [x] `plugins/nuxt/` keeps its skills, loses its `.mcp.json` and the script; its description
  drops "the playwright MCP server". A forward is not needed for the MCP (no hook path), but any
  path a skill cites must still exist (`tests/test_plugins.py`).
- [x] Generated `.claude/settings.json` (Nuxt frontend): `"playwright@ion-repo": false` in
  `enabledPlugins`, so it is known but off; turning it on = `"playwright@ion-repo": true` in
  `.claude/settings.local.json`. A repo whose settings are `kept` gets the same through
  `craft_plugins.py` if that is where enabled plugins are added.
- [ ] `ion repo update` on an existing Nuxt repo: the MCP no longer starts at session start
  (checked with `ps` in a fresh session of a copy of annski: no `@playwright/mcp`, no chromium).
- [x] Skills and docs that assume the MCP is always there say how to turn it on: `/nuxt:preview`
  (it uses the project's Playwright through `preview.mjs`, check it needs no MCP), ion-design's
  `/design:polish` visual audit if it calls MCP tools (one line in its ticket or a `/repo:report`
  there, ion-repo does not edit it), `docs/reference.md` and `.fr.md` (plugin table, line 193),
  READMEs if they name it.
- [x] Test in `tests/test_template.py`: Nuxt stack renders `playwright@ion-repo: false`; other
  stacks do not list it.

**Files**:
- `plugins/nuxt/.mcp.json`, `plugins/nuxt/scripts/playwright-mcp.sh`: move
- `plugins/nuxt/.claude-plugin/plugin.json`: edit (description)
- `plugins/playwright/`: new
- `.claude-plugin/marketplace.json`: edit
- `template/.claude/settings.json.jinja` (line 81, `plugins` list): edit
- `src/ion_repo/craft_plugins.py`: source of truth for kept settings, edit if needed
- `plugins/nuxt/skills/preview/SKILL.md`: edit if it relies on the MCP
- `docs/reference.md`, `docs/reference.fr.md`: edit
- `tests/test_template.py`, `tests/test_plugins.py`: test

**Done when**: a session of an updated Nuxt repo starts no Playwright process; with the
`settings.local.json` line, the `playwright` MCP tools appear and a screenshot works; tests above
green.
