// Run from the book root after MyST renders HTML. Configuration stays local.
import { existsSync, readFileSync, statSync } from 'node:fs';
import { join } from 'node:path';

const root = '_build/html';
const json = path => JSON.parse(readFileSync(path, 'utf8'));
const { search = {}, staticDirs = [], staticFiles = [], required = [], maxBytes } = json('scripts/site-check.json');
// Some book-theme builds keep the manifest in site/ and publish to _public/.
const assetDir = existsSync(join(root, '_public')) ? '_public' : 'build';
const assets = json(assetDir === '_public' ? '_build/site/public.json' : join(root, 'public.json'));
if (!Array.isArray(assets) || !assets.length) throw new Error('Empty or invalid public.json');

function size(file) {
  if (file.split('/').includes('..')) throw new Error('Invalid site path: ' + file);
  const info = statSync(join(root, file));
  if (!info.isFile()) throw new Error('Expected a file: ' + file);
  return info.size;
}

const published = new Set();
let bytes = 0;
for (const entry of assets) {
  const name = entry.replace(/^\//, '');
  // The theme omits these hidden H5P development files and language templates.
  if (/^h5p\/libraries\/.*\/\.(h5pignore|gitmodules|travis\.yml|babelrc|jshintrc|en\.json)$/.test(name)) continue;
  // Embedded activities depend on stable URLs, even when a build/ copy exists.
  const stable = staticFiles.includes(name) || staticDirs.some(dir => name.startsWith(dir + '/'));
  const file = stable ? name : assetDir + '/' + name;
  if (!published.has(file)) bytes += size(file);
  published.add(file);
}
for (const file of required) {
  if (!published.has(file) || !size(file)) throw new Error('Missing or empty public asset: ' + file);
}
if (maxBytes !== undefined && bytes > maxBytes) throw new Error(`Public assets exceed ${maxBytes} bytes: ${bytes}`);
console.log(`Verified ${published.size} public files (${bytes} bytes including available exports).`);

if (Object.keys(search).length) {
  const { records } = json(join(root, 'myst.search.json'));
  if (!records.length) throw new Error('Empty search index');
  const pages = new Set(records.map(({ url }) => url.split(/[?#]/)[0].split('/').filter(Boolean).at(-1)));
  for (const [slug, expected] of Object.entries(search)) {
    if (pages.has(slug) !== expected) throw new Error('Unexpected search visibility: ' + slug);
    if (!size(slug + '/index.html')) throw new Error('Empty page: ' + slug);
  }
  console.log('Verified publication and search visibility for ' + Object.keys(search).join(', '));
}
