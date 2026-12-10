import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { listSites, readSite } from '../fleet.mjs';

const FLEET = { formulas: { standard: {} }, cases: ['website'], coreVersion: '1.1.0', coreTags: ['1.0.0'] };
const VALID_SITE = `slug = "demo"
formula = "standard"
case = "website"
languages = ["en", "fr"]
core = "1.1.0"
studio = "https://api.example.org"
`;

function fleetWith(siteToml) {
  const root = mkdtempSync(join(tmpdir(), 'fleet-'));
  mkdirSync(join(root, 'sites', 'demo'), { recursive: true });
  writeFileSync(join(root, 'sites', 'demo', 'site.toml'), siteToml);
  return root;
}

test('a complete site.toml has no problem', () => {
  const root = fleetWith(VALID_SITE);
  assert.deepEqual(listSites(root), ['demo']);
  assert.deepEqual(readSite(root, 'demo', FLEET).problems, []);
});

test('each wrong field is named', () => {
  const wrong = VALID_SITE.replace('"demo"', '"other"')
    .replace('"standard"', '"gold"')
    .replace('["en", "fr"]', '[]')
    .replace('"1.1.0"', '"0.9.0"')
    .replace('https://', 'http://');
  const fields = readSite(fleetWith(wrong), 'demo', FLEET).problems.map(
    (problem) => problem.split(':')[0],
  );
  assert.deepEqual(fields, ['slug', 'formula', 'languages', 'core', 'studio']);
});

test('a core is the current version or a tagged one', () => {
  const core = (version) =>
    readSite(fleetWith(VALID_SITE.replace('"1.1.0"', `"${version}"`)), 'demo', FLEET).problems;
  assert.deepEqual(core('1.0.0'), []);
  assert.match(core('0.9.0')[0], /^core: .*needs its tag core-v0.9.0 \(tags: core-v1.0.0\)/);
  assert.match(core('latest')[0], /^core: a version/);
});
