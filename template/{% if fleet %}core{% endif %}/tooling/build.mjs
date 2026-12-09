// Builds one site into sites/<slug>/dist, with the Cloudflare Worker's configuration beside it:
//   node core/tooling/build.mjs <slug>
import { spawnSync } from 'node:child_process';
import { writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';
import { argv, execPath, exit } from 'node:process';
import { fileURLToPath } from 'node:url';

import { FLEET_ROOT } from './fleet.mjs';

const WORKER_COMPATIBILITY_DATE = '2026-12-01';

/** Runs Astro on one site; `isCaptured` keeps its output instead of showing it. */
export function runAstro(root, slug, command, { isCaptured = false, extra = [] } = {}) {
  const require = createRequire(join(root, 'package.json'));
  const packagePath = require.resolve('astro/package.json');
  const { bin } = require(packagePath);
  const astro = join(dirname(packagePath), typeof bin === 'string' ? bin : bin.astro);
  const outcome = spawnSync(
    execPath,
    // An absolute root: `astro dev` run by an agent restarts itself from inside it.
    [astro, command, '--root', join(root, 'sites', slug), ...extra],
    { cwd: root, encoding: 'utf8', stdio: isCaptured ? 'pipe' : 'inherit' },
  );
  const output = `${outcome.stdout ?? ''}${outcome.stderr ?? ''}`;
  return { isOk: outcome.status === 0, output };
}

export function writeWorkerConfig(root, slug) {
  const worker = {
    name: slug,
    compatibility_date: WORKER_COMPATIBILITY_DATE,
    assets: { directory: './dist', not_found_handling: '404-page' },
  };
  writeFileSync(
    join(root, 'sites', slug, 'wrangler.jsonc'),
    `${JSON.stringify(worker, null, 2)}\n`,
  );
}

if (argv[1] === fileURLToPath(import.meta.url)) {
  const [slug] = argv.slice(2);
  if (!slug) {
    console.error('Which site? node core/tooling/build.mjs <slug>');
    exit(2);
  }
  const { isOk } = runAstro(FLEET_ROOT, slug, 'build');
  if (isOk) writeWorkerConfig(FLEET_ROOT, slug);
  exit(isOk ? 0 : 1);
}
