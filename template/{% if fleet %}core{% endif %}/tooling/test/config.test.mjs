import assert from 'node:assert/strict';
import { mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';
import { pathToFileURL } from 'node:url';

import { siteConfig } from '../../config.mjs';

const SITE_TOML = `slug = "demo"
languages = ["en"]
studio = "https://api.example.org"
`;

function configOf(siteToml) {
  const directory = mkdtempSync(join(tmpdir(), 'site-'));
  writeFileSync(join(directory, 'site.toml'), siteToml);
  return siteConfig(pathToFileURL(join(directory, 'astro.config.mjs')).href);
}

// Without `site`, Astro writes neither canonical links nor absolute sharing images.
test("the site's address in site.toml reaches Astro", () => {
  const config = configOf(`${SITE_TOML}url = "https://demo.example.org"\n`);
  assert.equal(config.site, 'https://demo.example.org');
});

test('a site with no address yet is built without one', () => {
  assert.equal(configOf(SITE_TOML).site, undefined);
});
