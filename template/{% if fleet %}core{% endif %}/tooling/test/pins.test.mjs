import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { test } from 'node:test';

import { exportSite, listCoreTags, pinnedVersion } from '../pins.mjs';
import { tagCore } from '../tag.mjs';

function write(root, path, content) {
  mkdirSync(join(root, path, '..'), { recursive: true });
  writeFileSync(join(root, path), content);
}

function git(root, ...args) {
  const outcome = spawnSync('git', ['-c', 'user.name=t', '-c', 'user.email=t@example.org', ...args], {
    cwd: root,
    encoding: 'utf8',
  });
  assert.equal(outcome.status, 0, outcome.stderr);
}

function commitCore(root, version, layout) {
  write(root, 'core/package.json', JSON.stringify({ version }));
  write(root, 'core/components/Layout.astro', layout);
  write(root, 'package.json', JSON.stringify({ name: 'fleet', version: '0.1.0' }));
  write(root, 'pnpm-lock.yaml', `lock ${version}\n`);
  git(root, 'add', '-A');
  git(root, 'commit', '-q', '-m', `core ${version}`);
}

/** A fleet whose core was 1.0.0 (tagged) and is now 1.1.0, with one site on each. */
function fleetWithTwoCores() {
  const root = mkdtempSync(join(tmpdir(), 'pins-'));
  git(root, 'init', '-q');
  write(root, 'sites/old/site.toml', 'slug = "old"\ncore = "1.0.0"\n');
  write(root, 'sites/old/src/index.astro', 'old page');
  commitCore(root, '1.0.0', 'layout one');
  assert.equal(tagCore(root, '1.0.0').isOk, true);
  commitCore(root, '1.1.0', 'layout two');
  write(root, 'sites/old/dist/index.html', 'built');
  return root;
}

test('the tagged versions are the ones with a core-v tag', () => {
  const root = fleetWithTwoCores();
  git(root, 'tag', 'v9.9.9');
  assert.deepEqual(listCoreTags(root), ['1.0.0']);
});

test('a site is pinned when its core is not the current one', () => {
  const fleet = { coreVersion: '1.1.0' };
  assert.equal(pinnedVersion({ core: '1.0.0' }, fleet), '1.0.0');
  assert.equal(pinnedVersion({ core: '1.1.0' }, fleet), null);
  assert.equal(pinnedVersion(null, fleet), null);
});

test('a core is tagged once, on its own commit', () => {
  const root = fleetWithTwoCores();
  assert.match(tagCore(root, '1.0.0').message, /another commit/);
  assert.equal(tagCore(root, '1.1.0').isOk, true);
  assert.match(tagCore(root, '1.1.0').message, /already on HEAD/);
  write(root, 'core/components/Layout.astro', 'edited');
  assert.match(tagCore(root, '1.2.0').message, /uncommitted/);
});

test('a site pinned to a tag leaves with that core, its lock and its folder of today', () => {
  const root = fleetWithTwoCores();
  const folder = join(mkdtempSync(join(tmpdir(), 'out-')), 'old');
  exportSite(root, 'old', '1.0.0', folder);
  assert.equal(readFileSync(join(folder, 'core/components/Layout.astro'), 'utf8'), 'layout one');
  assert.equal(readFileSync(join(folder, 'pnpm-lock.yaml'), 'utf8'), 'lock 1.0.0\n');
  assert.equal(JSON.parse(readFileSync(join(folder, 'package.json'), 'utf8')).name, 'old');
  assert.equal(readFileSync(join(folder, 'sites/old/src/index.astro'), 'utf8'), 'old page');
  assert.equal(existsSync(join(folder, 'sites/old/dist')), false);
  assert.match(readFileSync(join(folder, '.gitignore'), 'utf8'), /node_modules/);
});

test('a site on the current core leaves with the core as it is', () => {
  const root = fleetWithTwoCores();
  const folder = join(mkdtempSync(join(tmpdir(), 'out-')), 'old');
  exportSite(root, 'old', null, folder);
  assert.equal(readFileSync(join(folder, 'core/components/Layout.astro'), 'utf8'), 'layout two');
});

test('a tag that is missing, or that carries another version, stops the export', () => {
  const root = fleetWithTwoCores();
  const folder = join(mkdtempSync(join(tmpdir(), 'out-')), 'old');
  assert.throws(() => exportSite(root, 'old', '0.5.0', folder), /no git tag core-v0.5.0/);
  git(root, 'tag', 'core-v1.5.0', 'HEAD');
  assert.throws(() => exportSite(root, 'old', '1.5.0', folder), /holds core 1.1.0/);
});
