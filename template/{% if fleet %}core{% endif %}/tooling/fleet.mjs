// Reads the fleet (core/fleet.toml, the core's version) and each site's site.toml.
import { existsSync, readdirSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { parse } from 'smol-toml';

export const FLEET_ROOT = join(dirname(fileURLToPath(import.meta.url)), '..', '..');

// A Cloudflare Worker's name, which a slug is.
const SLUG_PATTERN = /^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/;
const LANGUAGE_PATTERN = /^[a-z]{2}(?:-[A-Z]{2})?$/;

export function listSites(root) {
  const folder = join(root, 'sites');
  if (!existsSync(folder)) return [];
  return readdirSync(folder, { withFileTypes: true })
    .filter((entry) => entry.isDirectory() && !entry.name.startsWith('.'))
    .map((entry) => entry.name)
    .sort();
}

export function readFleet(root) {
  const settings = parse(readFileSync(join(root, 'core', 'fleet.toml'), 'utf8'));
  const { version } = JSON.parse(readFileSync(join(root, 'core', 'package.json'), 'utf8'));
  return {
    formulas: settings.formulas ?? {},
    cases: settings.cases ?? [],
    allowedDomains: settings.allowed_domains ?? [],
    trackerDomains: settings.tracker_domains ?? [],
    coreVersion: version,
  };
}

function languageProblems(languages) {
  if (!Array.isArray(languages) || languages.length === 0) return ['languages: a list of codes'];
  const wrong = languages.filter((code) => !LANGUAGE_PATTERN.test(String(code)));
  if (wrong.length > 0) return [`languages: unknown code ${wrong.join(', ')}`];
  if (new Set(languages).size !== languages.length) return ['languages: a code twice'];
  return [];
}

function fieldProblems(site, slug, fleet) {
  const problems = [];
  if (site.slug !== slug) problems.push(`slug: must be the folder's name, ${slug}`);
  if (!SLUG_PATTERN.test(slug)) problems.push('slug: lowercase letters, digits and inner dashes');
  if (!Object.hasOwn(fleet.formulas, site.formula)) {
    problems.push(`formula: one of ${Object.keys(fleet.formulas).join(', ')} (core/fleet.toml)`);
  }
  if (!fleet.cases.includes(site.case)) {
    problems.push(`case: one of ${fleet.cases.join(', ')} (core/fleet.toml)`);
  }
  problems.push(...languageProblems(site.languages));
  if (site.core !== fleet.coreVersion) {
    problems.push(`core: this fleet's core is ${fleet.coreVersion}, no other can be built yet`);
  }
  if (!String(site.studio ?? '').startsWith('https://')) problems.push('studio: an https:// address');
  return problems;
}

/** The site of `sites/<slug>/site.toml`, with what is wrong with it. */
export function readSite(root, slug, fleet) {
  let site;
  try {
    site = parse(readFileSync(join(root, 'sites', slug, 'site.toml'), 'utf8'));
  } catch (error) {
    return { site: null, problems: [`sites/${slug}/site.toml: ${error.message.split('\n')[0]}`] };
  }
  return { site, problems: fieldProblems(site, slug, fleet) };
}
