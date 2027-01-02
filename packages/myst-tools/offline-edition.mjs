import { createHash } from 'node:crypto';
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';

// Index the final web edition, including theme chunks outside public.json.
export function indexEdition(output) {
  const files = [];
  const digest = createHash('sha256');
  let bytes = 0;
  function visit(dir) {
    for (const entry of readdirSync(join(output, dir), { withFileTypes: true }).sort((a,b) => a.name.localeCompare(b.name, 'en'))) {
      const name = dir + entry.name;
      if (entry.name.startsWith('.') || /^(exports\/|service-worker\.js$|offline-edition\.json$|sitemap\.xml$|robots\.txt$)|\.(map|pdf|docx|epub)$/i.test(name)) continue;
      if (entry.isDirectory()) visit(name + '/');
      if (!entry.isFile()) continue;
      const data = readFileSync(join(output, name));
      bytes += data.length;
      files.push(name.split('/').map(encodeURIComponent).join('/'));
      digest.update(JSON.stringify([name, data.length])).update(data);
    }
  }
  visit('');
  writeFileSync(join(output, 'offline-edition.json'), JSON.stringify({ version: digest.digest('hex'), bytes, files }));
}
