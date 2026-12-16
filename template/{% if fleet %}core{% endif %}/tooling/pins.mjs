// A site pinned to an older core is built apart, with that core's code and dependencies:
//   core/, package.json, the lock... of the tag `core-vX.Y.Z`, and the site's own folder of today.
// The same assembly is what `export.mjs` writes to a standalone folder when a site leaves.
import { spawnSync } from 'node:child_process';
import { cpSync, existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

export const CORE_TAG_PREFIX = 'core-v';
export const VERSION_PATTERN = /^\d+\.\d+\.\d+$/;

// What a core version is made of, at the root of the repository.
const CORE_FILES = [
  'core',
  'package.json',
  'pnpm-lock.yaml',
  'pnpm-workspace.yaml',
  'tsconfig.json',
  '.nvmrc',
];
const SITE_LEFTOVERS = new Set(['dist', '.astro', 'node_modules']);
const MAX_ARCHIVE_BYTES = 512 * 1024 * 1024;
export const FLEET_CACHE = '.fleet';
// What Tailwind must not scan, as in the fleet's own .gitignore: the build and the lock hold only
// what the sources say.
const GITIGNORE = 'node_modules/\nsites/*/dist/\nsites/*/.astro/\n';
const READY_MARK = '.assembled';

const tagName = (version) => `${CORE_TAG_PREFIX}${version}`;

function git(root, args, options = {}) {
  return spawnSync('git', args, { cwd: root, maxBuffer: MAX_ARCHIVE_BYTES, ...options });
}

/** The versions that have a tag `core-vX.Y.Z`, empty when git cannot say. */
export function listCoreTags(root) {
  const outcome = git(root, ['tag', '--list', `${CORE_TAG_PREFIX}*`], { encoding: 'utf8' });
  if (outcome.status !== 0) return [];
  return outcome.stdout
    .split('\n')
    .map((line) => line.trim().slice(CORE_TAG_PREFIX.length))
    .filter((version) => VERSION_PATTERN.test(version));
}

/** The version a site is pinned to, null when it builds against today's core. */
export function pinnedVersion(site, fleet) {
  return site?.core && site.core !== fleet.coreVersion ? site.core : null;
}

function fail(message) {
  throw new Error(message);
}

function run(root, argv, what) {
  const [command, ...args] = argv;
  // Standard output stays free for a report (`check.mjs --json`): the install talks on stderr.
  const outcome = spawnSync(command, args, { cwd: root, stdio: ['ignore', 2, 2] });
  if (outcome.status !== 0) fail(`${what} failed`);
}

/** Writes the core of `version` (its tag) into `folder`, no site in it. */
function writeTaggedCore(root, version, folder) {
  const tag = tagName(version);
  const listing = git(root, ['ls-tree', '--name-only', tag], { encoding: 'utf8' });
  if (listing.status !== 0) fail(`no git tag ${tag}: fetch the tags, or tag that core`);
  const present = new Set(listing.stdout.split('\n'));
  const files = CORE_FILES.filter((file) => present.has(file));
  const archive = git(root, ['archive', '--format=tar', tag, '--', ...files]);
  if (archive.status !== 0) fail(`git archive ${tag} failed`);
  mkdirSync(folder, { recursive: true });
  const unpacked = spawnSync('tar', ['-x', '-C', folder], { input: archive.stdout });
  if (unpacked.status !== 0) fail(`unpacking ${tag} failed`);
  const { version: found } = JSON.parse(readFileSync(join(folder, 'core', 'package.json'), 'utf8'));
  if (found !== version) fail(`${tag} holds core ${found}: a tag names the version it carries`);
}

/** Writes today's core (the working tree) into `folder`, no site in it. */
function writeCurrentCore(root, folder) {
  mkdirSync(folder, { recursive: true });
  for (const file of CORE_FILES.filter((name) => existsSync(join(root, name)))) {
    cpSync(join(root, file), join(folder, file), { recursive: true });
  }
}

function writeSite(root, slug, folder) {
  const target = join(folder, 'sites', slug);
  rmSync(target, { recursive: true, force: true });
  cpSync(join(root, 'sites', slug), target, {
    recursive: true,
    filter: (source) => !SITE_LEFTOVERS.has(source.split(/[\\/]/).at(-1)),
  });
}

/**
 * The folder where `slug` is built against the core `version` (a tag), dependencies installed
 * from that tag's lock. The core and its install are kept per version under .fleet/ (ignored by git),
 * a tag never changes; only the site's folder is copied again each time.
 */
export function assemblePinned(root, slug, version) {
  const folder = join(root, FLEET_CACHE, tagName(version));
  if (!existsSync(join(folder, READY_MARK))) {
    rmSync(folder, { recursive: true, force: true });
    writeTaggedCore(root, version, folder);
    writeFileSync(join(folder, '.gitignore'), GITIGNORE);
    // Its own repository: Tailwind then scans it as it scans a standalone folder, not as part of
    // the fleet's, which ignores this folder and would change what the stylesheet holds.
    run(folder, ['git', 'init', '--quiet'], 'git init');
    run(
      folder,
      ['pnpm', 'install', '--frozen-lockfile', '--config.strict-dep-builds=false'],
      'pnpm install',
    );
    writeFileSync(join(folder, READY_MARK), '');
  }
  writeSite(root, slug, folder);
  return folder;
}

/** Brings the `dist` of a build made apart back beside the site. */
export function collectDist(root, slug, folder) {
  const target = join(root, 'sites', slug, 'dist');
  rmSync(target, { recursive: true, force: true });
  cpSync(join(folder, 'sites', slug, 'dist'), target, { recursive: true });
}

/** Writes the fleet cut down to one site into `destination`: its core, its lock, its folder. */
export function exportSite(root, slug, version, destination) {
  if (existsSync(destination) && existsSync(join(destination, 'package.json'))) {
    fail(`${destination} already holds a project`);
  }
  if (version) writeTaggedCore(root, version, destination);
  else writeCurrentCore(root, destination);
  writeSite(root, slug, destination);
  const manifest = join(destination, 'package.json');
  const settings = JSON.parse(readFileSync(manifest, 'utf8'));
  writeFileSync(manifest, `${JSON.stringify({ ...settings, name: slug }, null, 2)}\n`);
  writeFileSync(join(destination, '.gitignore'), GITIGNORE);
}
