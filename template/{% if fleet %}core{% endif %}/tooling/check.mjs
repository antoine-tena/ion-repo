// The checks of a fleet's sites, run by `ion repo check`:
//   node core/tooling/check.mjs [--json] <slug>... | --all
// Exit code 0: they pass; 1: a check fails; 2: no such site. `--json` takes one site.
import { join } from 'node:path';
import { argv, exit } from 'node:process';
import { fileURLToPath } from 'node:url';
import { stripVTControlCharacters } from 'node:util';

import { runSiteAstro, writeWorkerConfig } from './build.mjs';
import { FLEET_ROOT, listSites, readFleet, readSite } from './fleet.mjs';
import {
  languageProblems,
  listPages,
  surveyPage,
  trackerProblems,
  weightProblems,
} from './pages.mjs';

const OUTPUT_TAIL_LINES = 30;
const EXIT_CHECK_FAILED = 1;
const EXIT_USAGE = 2;

const tail = (output) =>
  stripVTControlCharacters(output).trim().split('\n').slice(-OUTPUT_TAIL_LINES).join('\n');

function entries(name, problems) {
  if (problems.length === 0) return [{ name, passed: true, detail: '', page: '' }];
  return problems.map(({ detail, page = '' }) => ({ name, passed: false, detail, page }));
}

function astroCheck(root, slug, name, command) {
  const { isOk, output } = runSiteAstro(root, slug, command, { isCaptured: true });
  return entries(name, isOk ? [] : [{ detail: tail(output) }]);
}

function builtChecks(root, slug, site, fleet) {
  const dist = join(root, 'sites', slug, 'dist');
  const surveys = listPages(dist).map((page) => surveyPage(dist, page));
  const studioHost = new URL(site.studio).hostname;
  const allowed = [...fleet.allowedDomains, studioHost];
  return [
    ...entries('weight', weightProblems(surveys, fleet.formulas[site.formula].max_page_kb)),
    ...entries('trackers', trackerProblems(surveys, allowed, fleet.trackerDomains)),
    ...entries('languages', languageProblems(surveys, site.languages)),
  ];
}

export function checkSite(root, slug) {
  const fleet = readFleet(root);
  const { site, problems } = readSite(root, slug, fleet);
  const checks = entries(
    'site.toml',
    problems.map((detail) => ({ detail })),
  );
  if (problems.length === 0) {
    checks.push(...astroCheck(root, slug, 'types', 'check'));
    const build = astroCheck(root, slug, 'build', 'build');
    checks.push(...build);
    if (build.every((check) => check.passed)) {
      writeWorkerConfig(root, slug);
      checks.push(...builtChecks(root, slug, site, fleet));
    }
  }
  return { slug, passed: checks.every((check) => check.passed), checks };
}

function printReport({ slug, checks }) {
  console.log(`site ${slug}`);
  for (const { name, passed, detail, page } of checks) {
    const where = page ? ` ${page}:` : '';
    console.log(passed ? `  ok    ${name}` : `  FAIL  ${name}:${where} ${detail}`);
  }
}

function main(argumentsGiven) {
  const isJson = argumentsGiven.includes('--json');
  const named = argumentsGiven.filter((argument) => !argument.startsWith('--'));
  const known = listSites(FLEET_ROOT);
  const slugs = argumentsGiven.includes('--all') || named.length === 0 ? known : named;
  const unknown = slugs.filter((slug) => !known.includes(slug));
  if (unknown.length > 0 || (isJson && slugs.length !== 1)) {
    console.error(
      unknown.length > 0 ? `No such site: ${unknown.join(', ')}` : '--json takes one site',
    );
    return EXIT_USAGE;
  }
  if (slugs.length === 0) console.log('No site yet: nothing to check.');
  const reports = slugs.map((slug) => {
    const report = checkSite(FLEET_ROOT, slug);
    if (isJson) console.log(JSON.stringify(report));
    else printReport(report);
    return report;
  });
  return reports.every((report) => report.passed) ? 0 : EXIT_CHECK_FAILED;
}

if (argv[1] === fileURLToPath(import.meta.url)) exit(main(argv.slice(2)));
