---
name: preview
description: See a frontend page or dialog as users do, or sweep a list of routes across phones, tablet, laptops, desktop and 4K screens to list horizontal overflows, overflowing elements and console errors. Use to check a rendering (new page, dialog, visual touch-up, mobile overflow, full responsive sweep) or when the user asks to see something.
argument-hint: "<path or URL>... [--sweep] [account]"
---

The `preview.mjs` script is in the plugin's `scripts/` directory, two levels above this skill
(`${CLAUDE_SKILL_DIR}/../../scripts/preview.mjs`). It uses the project's Playwright Chromium; a
project without `@playwright/test` gets the command that adds it, to run with the user's yes.

1. **The site must answer**: the base is `url=` of `.playwright/config` (otherwise
   `http://localhost:3000`). If it does not answer (`curl -s -o /dev/null -w '%{http_code}'`),
   start it with the project's dev server skill if it has one (`dev`), otherwise `pnpm dev` in
   the background, and wait until it answers.
2. **Capture**, from the frontend directory (the one with `@playwright/test`):
   ```bash
   node <scripts>/preview.mjs /account/profile --account member --wait-for '[role=dialog]' --name whats-new
   node <scripts>/preview.mjs / /about /pricing --sweep
   ```
   - Pass one or more routes/URLs. `--sweep` tests every route at eight sizes: the three phones
     (`iphone-16`, `galaxy-a55`, `galaxy-s24`), `820x1180`, `1440x900`, `1920x1080`, `2560x1440` and
     `3840x2160`.
   - `--account <name>`: log in with `login_<name>` of `.playwright/config` (password:
     `.playwright/token`, else `secrets get .playwright/token` from Bitwarden); `--account default` takes `login=`. Without `--account`: visitor.
     Each device starts from a fresh browser (empty localStorage): a "seen once" dialog reopens.
   - `--wait-for <selector>`: wait for an element (a dialog, a loaded table) before the
     screenshot; `--full-page`: the whole height; `--output`: another directory than
     `.playwright/captures/preview/`.
   On a single route without `--sweep`, the script prints one line per device (name, file, and any
   `HORIZONTAL OVERFLOW`, overflowing elements or console errors). With `--sweep` or multiple
   routes, it prints **only the faulty `(route, size)` lines** (or `OK: 0 faults` when all pass).
3. **Read the images of the listed faults first** (Read tool on each listed PNG), or all four
   screenshots on a single-route preview, and judge: nothing cut off or overlapping, text readable
   without zooming, touch targets large enough, whole dialog on screen, no overflow. The project's
   design (skill `design-system` if there is one) is the reference.
4. **Report** device by device, briefly: what works, what does not with the screenshot at
   fault, and the proposed fix. Fix only if the user asked for it.

The accounts of `.playwright/config` can act on production when the frontend talks to the
production API: buy nothing, send nothing, only look.
