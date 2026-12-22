# ion-repo#T-423 · `/nuxt:preview` needs `@playwright/test`, which a generated site lacks
- **Type**: bug
- **Priority**: 🟡 normal
- **Status**: done on feat/t160-t423-front-smoke-preview (2026-12-22), to merge. Already true on develop (cache fallback of preview.mjs, skill's MCP rules); checked, no code change.
- **Opened**: 2026-11-02
- **Effort**: S · **Owner**: — · **Due**: —
- **Release**: v0.5.1
- **Origin**: `/learn:distill` of the sessions of 2026-11-02, two sessions on a Nuxt site (18:05, 18:18)

`node plugins/nuxt/scripts/preview.mjs` fails with "Cannot find module '@playwright/test'": the
generated Nuxt project does not depend on it, so each session falls back on the Playwright MCP by
hand. Either the template adds `@playwright/test` to the dev dependencies, or the script runs from
the plugin's own install (`npx -y`), without touching the project.
- [x] `/nuxt:preview` works on a fresh `ion repo new` Nuxt site.
- [x] The skill says where the Playwright MCP may write: `.playwright/captures/` of the project; it
  refuses `/tmp` ("outside allowed roots"), which sessions tried each time.
- [x] Seen again: twelve `Read` calls failed on `.playwright/captures/` because the MCP writes under the main tree while the session sits in a worktree (`a23abff9` 22:06, `8b76df77` 13:23); the skill says which absolute path to read.
- [x] Seen again (`/learn:distill` of 2026-12-10): 18 refusals of a script under `/tmp`, and 11
  failures of `browser_run_code_unsafe` on `require` or a dynamic `import`, which it does not
  have (`567c4c1c` 21:06-23:02); the skill says both.

Checked on 2026-12-22 on a fresh `ion repo new` Nuxt site without `@playwright/test`, with an empty
`ION_PLAYWRIGHT_CACHE`: four captures written, rc 0; the first run took 5 min (install).
