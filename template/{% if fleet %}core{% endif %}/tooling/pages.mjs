// The checks of a built site: page weight, trackers, a page in every language.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { dirname, extname, join, relative, sep } from 'node:path';
import { gzipSync } from 'node:zlib';

import { cssResources, htmlResources, scriptImports } from './resources.mjs';

const BYTES_PER_KB = 1000;
// Served compressed; images and fonts already are.
const TEXT_EXTENSIONS = new Set(['.html', '.css', '.js', '.mjs', '.svg', '.json', '.xml', '.txt']);
const EXTERNAL_URL = /^(?:https?:)?\/\//i;
const IGNORED_URL = /^(?:data:|blob:|about:|#)/i;
const NOT_FOUND_ROUTE = '404.html';

export function listPages(dist) {
  return readdirSync(dist, { recursive: true })
    .map((path) => path.split(sep).join('/'))
    .filter((path) => path.endsWith('.html'))
    .sort();
}

function transferredBytes(path) {
  const content = readFileSync(path);
  return TEXT_EXTENSIONS.has(extname(path)) ? gzipSync(content).length : content.length;
}

function localFile(dist, from, url) {
  const [bare] = url.split(/[?#]/);
  const path = decodeURIComponent(bare);
  const file = path.startsWith('/') ? join(dist, path) : join(dirname(from), path);
  const isInside = !relative(dist, file).startsWith('..');
  return isInside && existsSync(file) && statSync(file).isFile() ? file : null;
}

function nestedResources(file) {
  const extension = extname(file);
  if (extension === '.css') return cssResources(readFileSync(file, 'utf8'));
  if (extension === '.js' || extension === '.mjs') return scriptImports(readFileSync(file, 'utf8'));
  return [];
}

/** Everything a page reaches: what it loads at once, the other hosts it names, its scripts. */
export function surveyPage(dist, page) {
  const htmlPath = join(dist, page);
  const { resources, scripts, language } = htmlResources(readFileSync(htmlPath, 'utf8'));
  const loaded = new Map([[htmlPath, transferredBytes(htmlPath)]]);
  const external = new Set();
  const seen = new Set();
  const queue = resources.map((resource) => ({ ...resource, from: htmlPath }));
  while (queue.length > 0) {
    const { urls, deferred, from } = queue.shift();
    const files = [];
    for (const url of urls) {
      if (EXTERNAL_URL.test(url)) external.add(url);
      else if (!IGNORED_URL.test(url)) files.push(localFile(dist, from, url));
    }
    const found = files.filter(Boolean);
    if (found.length === 0) continue;
    // Of alternative sizes, the heaviest the browser may pick.
    const heaviest = found
      .map((file) => ({ file, bytes: transferredBytes(file) }))
      .sort((first, second) => second.bytes - first.bytes)[0];
    const key = `${heaviest.file}:${deferred}`;
    if (seen.has(key)) continue;
    seen.add(key);
    if (!deferred) loaded.set(heaviest.file, heaviest.bytes);
    if (['.js', '.mjs'].includes(extname(heaviest.file))) {
      scripts.push(readFileSync(heaviest.file, 'utf8'));
    }
    for (const nested of nestedResources(heaviest.file)) {
      queue.push({ ...nested, deferred: deferred || nested.deferred, from: heaviest.file });
    }
  }
  const bytes = [...loaded.values()].reduce((total, size) => total + size, 0);
  return { page, bytes, external: [...external], scripts, htmlLanguage: language };
}

export function weightProblems(surveys, maxPageKb) {
  return surveys
    .filter((survey) => survey.bytes > maxPageKb * BYTES_PER_KB)
    .map((survey) => ({
      page: survey.page,
      detail: `${Math.ceil(survey.bytes / BYTES_PER_KB)} kB loaded, ${maxPageKb} kB at most`,
    }));
}

const isUnder = (host, domain) => host === domain || host.endsWith(`.${domain}`);

export function trackerProblems(surveys, allowedDomains, trackerDomains) {
  return surveys.flatMap((survey) => {
    const hosts = survey.external.map((url) => new URL(url, 'https://page.invalid').hostname);
    const foreign = hosts.filter((host) => !allowedDomains.some((domain) => isUnder(host, domain)));
    const named = trackerDomains.filter((domain) =>
      survey.scripts.some((script) => script.includes(domain)),
    );
    return [...new Set([...foreign, ...named])].map((host) => ({
      page: survey.page,
      detail: `loads or names ${host}`,
    }));
  });
}

function routeOf(page, languages) {
  const [defaultLanguage, ...others] = languages;
  const [first, ...rest] = page.split('/');
  return others.includes(first)
    ? { language: first, route: rest.join('/') }
    : { language: defaultLanguage, route: page };
}

export function languageProblems(surveys, languages) {
  const routed = surveys
    .map((survey) => ({ ...survey, ...routeOf(survey.page, languages) }))
    .filter((survey) => survey.route !== NOT_FOUND_ROUTE);
  const present = new Set(routed.map((survey) => `${survey.language} ${survey.route}`));
  const routes = [...new Set(routed.map((survey) => survey.route))];
  const missing = routes.flatMap((route) =>
    languages
      .filter((language) => !present.has(`${language} ${route}`))
      .map((language) => ({ page: route, detail: `no page in ${language}` })),
  );
  const mislabelled = routed
    .filter((survey) => !survey.htmlLanguage.startsWith(survey.language))
    .map((survey) => ({
      page: survey.page,
      detail: `<html lang> says ${survey.htmlLanguage || 'nothing'}, not ${survey.language}`,
    }));
  return [...missing, ...mislabelled];
}
