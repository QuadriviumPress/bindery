import { writeFileSync, readFileSync, statSync } from 'node:fs';
import { resolve, sep } from 'node:path';

// The caller supplies its locked MiniSearch constructor and extracted records.
export function writeIndex(MiniSearch, documents, output, includeDocuments) {
  const search = new MiniSearch({
    fields: ['title', 'content'],
    storeFields: ['title', 'url', 'preview'],
    searchOptions: { boost: { title: 2 }, fuzzy: 0.2, prefix: true },
  });
  search.addAll(documents);
  const data = { index: search.toJSON() };
  if (includeDocuments) {
    data.documents = documents.map(({ id, title, url, preview }) => ({ id, title, url, preview }));
  }
  const serialized = JSON.stringify(data);
  writeFileSync(output, serialized);
  return serialized.length;
}

export function verifySite(prefix, site = '_site') {
  function requireFile(relative) {
    const path = resolve(site, relative);
    if (!path.startsWith(resolve(site) + sep) || !statSync(path).isFile() || !statSync(path).size) {
      throw new Error('Missing or empty output: ' + relative);
    }
    return path;
  }
  for (const asset of ['book-viewer', 'book-config', 'icons', 'search', 'search-ui', 'vendor/minisearch']) {
    requireFile('assets/js/' + asset + '.js');
  }
  for (const style of ['theme', 'book', 'print']) requireFile('assets/css/' + style + '.css');
  if (!readFileSync(requireFile('index.html'), 'utf8').includes('<html')) {
    throw new Error('Invalid home page');
  }
  const { index } = JSON.parse(readFileSync(requireFile('search_index.json')));
  const records = Object.values(index.storedFields);
  if (!records.length || records.length !== index.documentCount) throw new Error('Invalid search count');
  for (const { url } of records) {
    if (!url.startsWith(prefix)) throw new Error('Wrong search prefix: ' + url);
    const path = decodeURIComponent(url.slice(prefix.length));
    requireFile(path.endsWith('/') ? path + 'index.html' : path);
  }
  console.log('Verified reader and', records.length, 'search destinations');
}
