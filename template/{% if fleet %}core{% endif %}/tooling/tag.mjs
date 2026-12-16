// Tags the current core version: `core-vX.Y.Z` on HEAD, so that a site can stay on it later.
//   node core/tooling/tag.mjs
// Nothing is pushed: `git push origin core-vX.Y.Z` once the tag is right.
import { spawnSync } from 'node:child_process';
import { argv, exit } from 'node:process';
import { fileURLToPath } from 'node:url';

import { FLEET_ROOT, readFleet } from './fleet.mjs';
import { CORE_TAG_PREFIX } from './pins.mjs';

const git = (root, ...args) => spawnSync('git', args, { cwd: root, encoding: 'utf8' });

/** Tags HEAD with the core's version: `{ isOk, message }`. */
export function tagCore(root, version) {
  const tag = `${CORE_TAG_PREFIX}${version}`;
  const dirty = git(root, 'status', '--porcelain', '--', 'core', 'package.json', 'pnpm-lock.yaml');
  if (dirty.stdout.trim()) {
    return { isOk: false, message: 'The core has uncommitted changes: commit them before tagging.' };
  }
  const head = git(root, 'rev-parse', 'HEAD').stdout.trim();
  const existing = git(root, 'rev-parse', '--verify', '--quiet', `${tag}^{commit}`);
  if (existing.status === 0) {
    const isHere = existing.stdout.trim() === head;
    return {
      isOk: isHere,
      message: isHere
        ? `${tag} is already on HEAD.`
        : `${tag} exists on another commit: bump the core's version before tagging.`,
    };
  }
  const created = git(root, 'tag', '-a', tag, '-m', `core ${version}`);
  if (created.status !== 0) return { isOk: false, message: created.stderr.trim() };
  return { isOk: true, message: `${tag} created on HEAD. Push it: git push origin ${tag}` };
}

if (argv[1] === fileURLToPath(import.meta.url)) {
  const { isOk, message } = tagCore(FLEET_ROOT, readFleet(FLEET_ROOT).coreVersion);
  (isOk ? console.log : console.error)(message);
  exit(isOk ? 0 : 1);
}
