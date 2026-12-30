import { readFileSync } from 'node:fs';
const index = JSON.parse(readFileSync('_site/search_index.json', 'utf8'));
if (!index.index?.documentCount || !readFileSync('_site/index.html', 'utf8').includes('<html')) {
  throw new Error('Missing home page or empty search index');
}
