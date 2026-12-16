// The Astro configuration every site shares: a site's astro.config.mjs only calls `siteConfig`.
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import tailwindcss from '@tailwindcss/vite';
import { defineConfig } from 'astro/config';
import { parse } from 'smol-toml';

const CORE_DIRECTORY = dirname(fileURLToPath(import.meta.url));

/** @param {string} configUrl `import.meta.url` of the site's astro.config.mjs */
export function siteConfig(configUrl) {
  const siteDirectory = dirname(fileURLToPath(configUrl));
  const site = parse(readFileSync(join(siteDirectory, 'site.toml'), 'utf8'));
  const [defaultLanguage] = site.languages;
  return defineConfig({
    // The public address: canonical links and absolute sharing images come from it.
    site: site.url,
    devToolbar: { enabled: false },
    i18n: {
      defaultLocale: defaultLanguage,
      locales: site.languages,
      routing: { prefixDefaultLocale: false },
    },
    vite: {
      plugins: [tailwindcss()],
      resolve: { alias: { '@core': CORE_DIRECTORY } },
      define: {
        'import.meta.env.FLEET_SLUG': JSON.stringify(site.slug),
        'import.meta.env.FLEET_LANGUAGES': JSON.stringify(site.languages),
        'import.meta.env.FLEET_STUDIO': JSON.stringify(site.studio),
      },
    },
  });
}
