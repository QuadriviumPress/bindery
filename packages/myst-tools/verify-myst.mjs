// Shared by QuadriviumPress books. Update through Bindery.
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

const { project = {} } = parse(fs.readFileSync('myst.yml', 'utf8'));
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
if (errors.length) throw new Error(errors.join('\n'));
console.log(`MyST metadata, offline files and ${pages.length} TOC pages verified.`);
