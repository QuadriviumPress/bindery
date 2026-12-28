// Shared by QuadriviumPress books. Update through Bindery.
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { parse } from 'yaml';

export const root = process.cwd();
const required = [
  'myst.yml', '.github/workflows/ci.yml', '.github/workflows/deploy.yml',
  'pwa/service-worker.js', 'pwa/offline.html', 'scripts/setup-pwa.mjs'
];
const missing = required.filter(file => !fs.statSync(file, { throwIfNoEntry: false })?.isFile());
if (missing.length) throw new Error(`Missing required files: ${missing.join(', ')}`);

const { project = {}, site = {} } = parse(fs.readFileSync('myst.yml', 'utf8'));
const errors = [];
for (const key of ['title', 'short_title', 'github', 'license']) {
  if (!project[key]) errors.push(`project.${key} is required`);
}
if (project.open_access !== true) errors.push('project.open_access must be true');

export const pages = [];
const seen = new Set();
function visit(entries) {
  if (!Array.isArray(entries)) throw new Error('Expected an array of TOC entries');
  for (const { file, children } of entries) {
    if (file) {
      const relative = path.relative(root, path.resolve(file));
      if (relative.startsWith('..' + path.sep) || path.isAbsolute(relative) ||
          !fs.statSync(file, { throwIfNoEntry: false })?.isFile()) {
        errors.push(`Missing or external TOC file: ${file}`);
      }
      if (seen.has(relative)) errors.push(`Duplicate TOC file: ${file}`);
      seen.add(relative);
      pages.push(file);
    }
    if (children) visit(children);
  }
}
visit(project.toc);
if (!pages.length) errors.push('project.toc must contain at least one page');

// The book commits a copy of reading.css above its local rules. Bring a copy
// from an earlier release up to date, and reject any other difference.
const style = site.options?.style;
let refreshed;
if (style && !fs.statSync(style, { throwIfNoEntry: false })?.isFile()) {
  errors.push(`Missing stylesheet: ${style}`);
} else if (style) {
  const packaged = name => fs.readFileSync(new URL(name, import.meta.url), 'utf8');
  const marker = '/* End QuadriviumPress reading styles. */\n';
  const shared = packaged('./reading.css');
  const text = fs.readFileSync(style, 'utf8');
  const end = text.indexOf(marker) + marker.length;
  const copy = text.slice(0, end);
  if (!text.includes(marker)) {
    errors.push(`${style} is missing the shared reading styles and their end marker`);
  } else if (copy !== shared) {
    const digest = createHash('sha256').update(copy).digest('hex');
    if (JSON.parse(packaged('./reading-history.json')).includes(digest)) {
      refreshed = shared + text.slice(end);
    } else {
      errors.push(`${style} differs from the shared reading styles. Move local rules below the ` +
        '"End QuadriviumPress reading styles" marker. If you have not edited that block, run npm ci.');
    }
  }
}
if (errors.length) throw new Error(errors.join('\n'));
if (refreshed) {
  fs.writeFileSync(style, refreshed);
  console.log(`Updated the shared reading styles in ${style}. Commit this change.`);
}
console.log(`MyST metadata, offline files and ${pages.length} TOC pages verified.`);
