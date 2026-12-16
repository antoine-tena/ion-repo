# playwright

The Playwright MCP server (`@playwright/mcp` 0.0.83) on a headless, isolated Chromium. Generated
Nuxt repos list it as **off** (`"playwright@ion-repo": false`): it costs a few hundred MB of node
plus a Chromium for the whole session, browser used or not. To use it, add to the repo's
`.claude/settings.local.json`:

```json
{ "enabledPlugins": { "playwright@ion-repo": true } }
```

Most needs (screenshots on several devices) are met by `/nuxt:preview`, which needs no MCP.
