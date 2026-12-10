// Runs one site locally, the first one without a slug: node core/tooling/dev.mjs [slug] [--port N]
import { argv, exit } from 'node:process';

import { runAstro } from './build.mjs';
import { FLEET_ROOT, listSites, readFleet, readSite } from './fleet.mjs';
import { pinnedVersion } from './pins.mjs';

const given = argv.slice(2);
const isSlugGiven = given.length > 0 && !given[0].startsWith('-');
const slug = isSlugGiven ? given[0] : listSites(FLEET_ROOT)[0];
if (!slug) {
  console.error('No site yet: copy core/templates/site/ to sites/<slug>/ and add its site.toml.');
  exit(1);
}
const fleet = readFleet(FLEET_ROOT);
const pinned = pinnedVersion(readSite(FLEET_ROOT, slug, fleet).site, fleet);
if (pinned) {
  console.error(`${slug} is pinned to core ${pinned}: dev runs today's core only (${fleet.coreVersion}).`);
  console.error('Set its `core` to the current version to work on it, or build it: pnpm build ' + slug);
  exit(1);
}
console.log(`site ${slug}`);
const { isOk } = runAstro(FLEET_ROOT, slug, 'dev', { extra: given.slice(isSlugGiven ? 1 : 0) });
exit(isOk ? 0 : 1);
