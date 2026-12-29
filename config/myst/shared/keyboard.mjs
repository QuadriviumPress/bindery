// Managed by Bindery. Run after HTML generation, including on export builds.
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

export function navigate(event) {
  if (event.defaultPrevented || event.repeat || event.isComposing ||
      event.ctrlKey || event.metaKey || event.altKey || event.shiftKey ||
      ![document.body, document.documentElement].includes(event.target) ||
      event.target.isContentEditable || !document.getSelection()?.isCollapsed ||
      document.querySelector('dialog[open], [aria-modal="true"]')) return;
  const direction = event.key === 'ArrowRight' ? 'next' : event.key === 'ArrowLeft' ? 'prev' : null;
  if (!direction) return;
  const label = direction === 'next' ? 'Next page' : 'Previous page';
  const link = document.querySelector(`a.myst-footer-link-${direction}, a[rel="${direction}"], a[aria-label="${label}"]`);
  if (link?.href) {
    event.preventDefault();
    link.click();
  }
}

export function install(directory) {
  const tag = `<script id="myst-keyboard">document.addEventListener('keydown', ${navigate});</script>`;
  for (const name of readdirSync(directory, { recursive: true })) {
    if (!name.endsWith('.html')) continue;
    const path = join(directory, name);
    const html = readFileSync(path, 'utf8');
    if (!html.includes('name="generator" content="mystmd"')) continue;
    const clean = html.replace(/<script id="myst-keyboard">[\s\S]*?<\/script>/g, '');
    const output = clean.replace('</body>', () => tag + '</body>');
    if (!output.includes(tag)) throw new Error(`Missing closing body in ${path}`);
    if (output !== html) writeFileSync(path, output);
  }
}

if (import.meta.main) install('_build/html');
