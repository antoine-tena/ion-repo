// What a built page loads: the references of its HTML, CSS and scripts. A resource is
// `{ urls, deferred }`: the browser loads one of the `urls`, at once unless `deferred`.
import { parse } from 'parse5';

const LOADED_LINKS = new Set(['stylesheet', 'preload', 'modulepreload']);
const HINTED_LINKS = new Set(['preconnect', 'dns-prefetch', 'prefetch', 'icon', 'manifest']);
const DEFERRED_MEDIA = new Set(['video', 'audio', 'source', 'track']);
const FONT_FACE = /@font-face\s*\{[^}]*\}/g;
const CSS_URL = /url\(\s*(["']?)([^"')]+)\1\s*\)|@import\s+(["'])([^"']+)\3/g;
// A font subset the browser fetches for plain latin text.
const LATIN_RANGE = /U\+0{1,4}(?:-|\?)|U\+0041/i;
const STATIC_IMPORT = /(?:\bfrom|\bimport)\s*(["'])(\.{1,2}\/[^"']+)\1/g;

const one = (url, deferred = false) => ({ urls: [url], deferred });

function cssReferences(css) {
  return [...css.matchAll(CSS_URL)].map((found) => found[2] ?? found[4]);
}

export function cssResources(css) {
  const fonts = (css.match(FONT_FACE) ?? []).flatMap((face) => {
    const [first] = cssReferences(face);
    const range = /unicode-range\s*:\s*([^;}]+)/i.exec(face)?.[1];
    return first ? [one(first, range !== undefined && !LATIN_RANGE.test(range))] : [];
  });
  return [...fonts, ...cssReferences(css.replace(FONT_FACE, '')).map((url) => one(url))];
}

export function scriptImports(script) {
  return [...script.matchAll(STATIC_IMPORT)].map((found) => one(found[2]));
}

const candidates = (srcset) =>
  srcset
    .split(/,\s+/)
    .map((candidate) => candidate.trim().split(/\s+/)[0])
    .filter(Boolean);

function imageResource(attributes, deferred) {
  const urls = attributes.srcset ? candidates(attributes.srcset) : [attributes.src].filter(Boolean);
  return { urls, deferred };
}

function elementResources(node, attributes) {
  const tag = node.tagName;
  const found = [];
  if (tag === 'link') {
    const relations = (attributes.rel ?? '').toLowerCase().split(/\s+/);
    if (relations.some((relation) => LOADED_LINKS.has(relation))) found.push(one(attributes.href));
    else if (relations.some((relation) => HINTED_LINKS.has(relation))) {
      found.push(one(attributes.href, true));
    }
  }
  if (tag === 'script' && attributes.src) found.push(one(attributes.src));
  if (tag === 'img') found.push(imageResource(attributes, attributes.loading === 'lazy'));
  if (tag === 'iframe' || tag === 'embed') found.push(one(attributes.src, attributes.loading === 'lazy'));
  if (tag === 'object') found.push(one(attributes.data));
  if (DEFERRED_MEDIA.has(tag) && node.parentNode.tagName !== 'picture') {
    found.push(imageResource(attributes, true));
  }
  if (tag === 'video' && attributes.poster) found.push(one(attributes.poster));
  if (tag === 'astro-island') {
    const deferred = attributes.client === 'visible';
    found.push(one(attributes['component-url'], deferred), one(attributes['renderer-url'], deferred));
  }
  if (attributes.style) found.push(...cssResources(attributes.style));
  return found;
}

/** A `<picture>` loads one source: the first one's, the others only named. */
function pictureResources(node) {
  const children = node.childNodes.filter((child) => child.tagName);
  const image = children.find((child) => child.tagName === 'img');
  const isLazy = image?.attrs.some((attr) => attr.name === 'loading' && attr.value === 'lazy');
  return children.map((child, index) => {
    const attributes = Object.fromEntries(child.attrs.map((attr) => [attr.name, attr.value]));
    return imageResource(attributes, index > 0 || Boolean(isLazy));
  });
}

const text = (node) => (node.childNodes ?? []).map((child) => child.value ?? '').join('');

export function htmlResources(html) {
  const resources = [];
  const scripts = [];
  let language = '';
  const visit = (node) => {
    const attributes = Object.fromEntries((node.attrs ?? []).map((attr) => [attr.name, attr.value]));
    if (node.tagName === 'html') language = attributes.lang ?? '';
    if (node.tagName === 'picture') {
      resources.push(...pictureResources(node));
      return;
    }
    if (node.tagName) resources.push(...elementResources(node, attributes));
    if (node.tagName === 'style') resources.push(...cssResources(text(node)));
    if (node.tagName === 'script' && !attributes.src) scripts.push(text(node));
    for (const child of node.childNodes ?? []) visit(child);
    if (node.content) visit(node.content);
  };
  visit(parse(html));
  const named = resources
    .map((resource) => ({ ...resource, urls: resource.urls.filter(Boolean) }))
    .filter((resource) => resource.urls.length > 0);
  return { resources: named, scripts, language };
}
