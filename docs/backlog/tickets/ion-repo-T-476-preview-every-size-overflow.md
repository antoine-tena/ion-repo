# ion-repo#T-476 · `/nuxt:preview` sweeps every page at every size and lists what overflows
- **Type**: improvement
- **Priority**: 🟡 normal
- **Status**: todo
- **Opened**: 2026-12-10
- **Effort**: M · **Owner**: — · **Due**: —
- **Session**: claude sonnet medium · agy gemini-4-hydrogen medium
- **Touches**: `plugins/nuxt/scripts/preview.mjs`, `plugins/nuxt/skills/preview/`, `tests/`;
  migration no; API contract no
- **Release**: v0.5.7
- **Origin**: `/learn:distill` of 2026-12-10, asked again and again across two sites
  (`a4ba6ea9` 10:02, `88d637c0` 14:39, `922506c4` 22:41)

"Screenshot every page in every format, check nothing goes past the screen" comes back after most
front work (phones, tablet, 13 to 21 inch laptops and screens, TV). The script knows three phones
and 1920×1080, so each session writes its own sweep in `/tmp`, then reads dozens of images to find
what a measure would have told it.

- [ ] One call takes a list of routes and a sweep option: the three phones of today, 820×1180,
  1440×900, 1920×1080, 2560×1440, 3840×2160.
- [ ] For each page and size, measured in the page: horizontal overflow, the elements that go past
  the viewport, console errors. Printed as a short list, the faulty ones only.
- [ ] The skill says to read the images of the listed faults first.
- [ ] Depends on ion-repo#T-423 (the script must run on a generated site).

## Files
- `plugins/nuxt/scripts/preview.mjs`: edit.
- `plugins/nuxt/skills/preview/SKILL.md`: edit.
- `tests/`: test, a page with a known overflow is listed, a page without one is not.

## Done when
One command on a site's routes names the page, the size and the element that overflows.
