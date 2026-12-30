// Index the built pages of a CNXML or LaTeX book. Runs as `postbuild`.
import { globSync, readFileSync } from 'node:fs';
import { matchesGlob, relative, sep } from 'node:path';
import * as cheerio from 'cheerio';
import MiniSearch from 'minisearch';
import { book } from './book.js';
import { writeIndex } from './index.js';

// Navigation hubs and print pages would match every search.
const hubs = ['assets/**', '**/offline.html', '**/404.html', '**/SUMMARY.html', 'index.html'];
const families = {
  cnxml: {
    ignore: [...hubs, '*/index.html'],
    // Formulas become spaces so that the surrounding words stay separate.
    prepare: $ => $('math').replaceWith(' '),
    // Some appendices are a single diagram described only by its alt text.
    text: $ => `${$('body').text()} ${$('img[alt]').map((_, el) => $(el).attr('alt')).get().join(' ')}`,
    // The viewer compares links literally and the contents use directory URLs.
    url: path => path.replace(/index\.html$/, ''),
    limit: Infinity,
    documents: false,
  },
  latex: {
    ignore: [...hubs, '**/book-index.html', 'print/**'],
    prepare: $ => $('.equation-block').remove(),
    text: $ => $('body').text().replace(/\\\((?:[^\\]|\\[^)])*\\\)/g, ' '),
    url: path => path,
    limit: 5000,
    documents: true,
  },
};

export function readPages(site, family, pathPrefix) {
  const rules = families[family];
  if (!rules) throw new Error('No shared indexer for ' + family);
  const documents = [];
  const files = globSync('**/*.html', { cwd: site })
    .map(path => path.split(sep).join('/'))
    .filter(path => !rules.ignore.some(pattern => matchesGlob(path, pattern)))
    .sort();
  for (const path of files) {
    const $ = cheerio.load(readFileSync(`${site}/${path}`, 'utf8'));
    $('script, style, nav, footer').remove();
    rules.prepare($);
    const title =
      ['h1.page-title', 'title', 'h1'].map(name => $(name).first().text().trim()).find(Boolean) ||
      'Untitled';
    const content = rules.text($).replace(/\s+/g, ' ').trim();
    if (content.length < 50) continue;
    documents.push({
      id: documents.length + 1,
      title,
      content: content.slice(0, rules.limit),
      url: pathPrefix + rules.url(path),
      preview: `${content.slice(0, 200).trim()}...`,
    });
  }
  if (!documents.length) throw new Error(`No pages to index in ${site}`);
  return documents;
}

if (import.meta.main) {
  const documents = readPages('_site', book.family, book.pathPrefix);
  const size = writeIndex(
    MiniSearch, documents, '_site/search_index.json', families[book.family].documents);
  console.log(`Indexed ${documents.length} pages in ${relative('.', '_site/search_index.json')} (${(size / 1024).toFixed(0)} KB)`);
}
