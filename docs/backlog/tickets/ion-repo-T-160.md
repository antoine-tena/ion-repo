# ion-repo#T-160 · A front with no backend ships a smoke test
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: done on feat/t160-t423-front-smoke-preview (2026-12-22), to merge. Built and run on fresh Nuxt, Next and Astro projects: passes, fails once the title is removed. Nuxt's page had no `<title>`: added in `nuxt.config.ts`. Found on the way, not fixed: a fresh Nuxt project fails `nuxt typecheck` (`experimentalMinChunkSize`).
- **Opened**: 2026-10-20
- **Effort**: M · **Owner**: @antoine-tena · **Due**: —
- **Origin**: training on the fleet (2026-10-20): a new `none` + Nuxt, Next or Astro project
  misses TESTS-PRESENT, the only gap left on a fresh repo (`test_template.py` exempts it)

Its only code is constants: a test of them would be filler. The test worth having is a smoke
test of the built site, the home page carrying the site title, through `node --test` (no
dependency): Astro's `dist/index.html`, Next's prerendered `.next/server/app/index.html`, Nuxt
prerendering `/` or its server started. Run after `build` in `ci.yml` and in `ion repo check`; then
drop the exemption.
