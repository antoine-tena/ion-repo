import assert from 'node:assert/strict';
import { mkdirSync, mkdtempSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { test } from 'node:test';

import {
  languageProblems,
  listPages,
  surveyPage,
  trackerProblems,
  weightProblems,
} from '../pages.mjs';

function dist(files) {
  const root = mkdtempSync(join(tmpdir(), 'dist-'));
  for (const [path, content] of Object.entries(files)) {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), content);
  }
  return root;
}

const surveysOf = (root) => listPages(root).map((page) => surveyPage(root, page));
const page = (body, lang = 'en') => `<html lang="${lang}"><body>${body}</body></html>`;
const HEAVY_IMAGE = Buffer.alloc(700_000);

test('an image loaded at once weighs, a deferred one does not', () => {
  const heavy = surveysOf(dist({ 'index.html': page('<img src="/a.jpg">'), 'a.jpg': HEAVY_IMAGE }));
  assert.equal(weightProblems(heavy, 600)[0].page, 'index.html');
  const lazy = surveysOf(
    dist({ 'index.html': page('<img src="/a.jpg" loading="lazy">'), 'a.jpg': HEAVY_IMAGE }),
  );
  assert.deepEqual(weightProblems(lazy, 600), []);
});

test('a font of another alphabet does not weigh', () => {
  const css = `@font-face{src:url(/latin.woff2),url(/latin.woff);unicode-range:U+0000-00FF}
@font-face{src:url(/viet.woff2);unicode-range:U+1EA0-1EF9}`;
  const root = dist({
    'index.html': page('<link rel="stylesheet" href="/site.css">'),
    'site.css': css,
    'latin.woff2': Buffer.alloc(1000),
    'latin.woff': HEAVY_IMAGE,
    'viet.woff2': HEAVY_IMAGE,
  });
  assert.deepEqual(weightProblems(surveysOf(root), 5), []);
});

test('a foreign script or a named tracker is reported, an allowed host is not', () => {
  const root = dist({
    'index.html': page(
      '<script src="https://cdn.other.test/x.js"></script>' +
        '<img src="https://api.example.org/logo.png">' +
        '<script>load("https://www.googletagmanager.com/gtm.js")</script>',
    ),
  });
  const problems = trackerProblems(surveysOf(root), ['example.org'], ['googletagmanager.com']);
  assert.deepEqual(
    problems.map((problem) => problem.detail),
    ['loads or names cdn.other.test', 'loads or names googletagmanager.com'],
  );
});

test('a page missing in a language is reported, the 404 page is not', () => {
  const root = dist({
    'index.html': page(''),
    'about/index.html': page(''),
    '404.html': page(''),
    'fr/index.html': page('', 'fr'),
  });
  assert.deepEqual(languageProblems(surveysOf(root), ['en', 'fr']), [
    { page: 'about/index.html', detail: 'no page in fr' },
  ]);
});
