// Compare the built site with the counts an importer recorded in
// source/manifest.json, so a conversion or theme change cannot drop content.
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

export function countNodes(node, counts = {}) {
  if (Array.isArray(node)) node.forEach(child => countNodes(child, counts));
  else if (node && typeof node === 'object') {
    if (typeof node.type === 'string') counts[node.type] = (counts[node.type] ?? 0) + 1;
    Object.values(node).forEach(child => countNodes(child, counts));
  }
  return counts;
}

/** `rendered` maps a source file to its node counts. */
export function compareRendered(pages, rendered) {
  const errors = [];
  const totals = { table: 0, image: 0, math: 0, listItem: 0 };
  for (const page of pages) {
    const counts = rendered.get(page.file);
    if (!counts) {
      errors.push(`No rendered page for ${page.file}`);
      continue;
    }
    const { table = 0, image = 0, listItem = 0, code = 0 } = counts;
    const math = (counts.math ?? 0) + (counts.inlineMath ?? 0);
    Object.entries({ table, image, math, listItem }).forEach(([name, count]) => { totals[name] += count; });
    if (table !== page.tables) errors.push(`${page.file}: expected ${page.tables} tables, rendered ${table}`);
    if (image < page.images) errors.push(`${page.file}: source figures lost (${page.images} source, ${image} rendered)`);
    if (math < page.math) errors.push(`${page.file}: source equations lost (${page.math} source, ${math} rendered)`);
    if (code) errors.push(`${page.file}: textbook content accidentally rendered as code`);
    if (page.list_items !== undefined && listItem !== page.list_items) {
      errors.push(`${page.file}: list items changed (${page.list_items} source, ${listItem} rendered)`);
    }
  }
  return { errors, totals };
}

export function run() {
  const { pages } = JSON.parse(fs.readFileSync('source/manifest.json', 'utf8'));
  if (!pages?.length) throw new Error('source/manifest.json lists no pages');
  const folder = '_build/site/content';
  const rendered = new Map();
  for (const file of fs.readdirSync(folder).filter(name => name.endsWith('.json'))) {
    const { mdast, location } = JSON.parse(fs.readFileSync(path.join(folder, file), 'utf8'));
    if (mdast && location) rendered.set(location.replace(/^\/+/, ''), countNodes(mdast));
  }
  const { errors, totals } = compareRendered(pages, rendered);
  if (errors.length) throw new Error(errors.join('\n'));
  console.log(`Rendered content verified: ${totals.table} tables, ${totals.image} figures, ` +
    `${totals.math} math expressions, ${totals.listItem} list items; no accidental code blocks.`);

  // A book can assert more about its own pages.
  const local = 'scripts/verify_rendered.py';
  if (fs.existsSync(local)) {
    const { status, error } = spawnSync('python3', [local], { stdio: 'inherit' });
    if (error) throw error;
    process.exitCode = status ?? 1;
  }
}
