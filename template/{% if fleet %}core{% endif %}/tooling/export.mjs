// A site leaves the fleet: the same assembly its build uses, written to a standalone folder.
//   node core/tooling/export.mjs <slug> <folder>
// The folder holds the site, the core it is pinned to (a tag) or today's core, and that core's lock:
// `pnpm install` then `pnpm build <slug>` build it alone.
import { resolve } from 'node:path';
import { argv, exit } from 'node:process';
import { fileURLToPath } from 'node:url';

import { FLEET_ROOT, listSites, readFleet, readSite } from './fleet.mjs';
import { exportSite, pinnedVersion } from './pins.mjs';

function main([slug, folder]) {
  if (!slug || !folder) {
    console.error('Which site, and where? node core/tooling/export.mjs <slug> <folder>');
    return 2;
  }
  if (!listSites(FLEET_ROOT).includes(slug)) {
    console.error(`No such site: ${slug}`);
    return 2;
  }
  const fleet = readFleet(FLEET_ROOT);
  const { site, problems } = readSite(FLEET_ROOT, slug, fleet);
  if (problems.length > 0) {
    console.error(problems.join('\n'));
    return 1;
  }
  try {
    exportSite(FLEET_ROOT, slug, pinnedVersion(site, fleet), resolve(folder));
  } catch (error) {
    console.error(error.message);
    return 1;
  }
  console.log(`site ${slug} written to ${resolve(folder)}: pnpm install, then pnpm build ${slug}`);
  return 0;
}

if (argv[1] === fileURLToPath(import.meta.url)) exit(main(argv.slice(2)));
