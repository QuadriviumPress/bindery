// Publish only configured print editions. Old chapter exports may remain on disk.
import { copyFileSync, existsSync, mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { parse } from 'yaml';

export function copyExports(root = process.cwd(), required = false) {
  const html = join(root, '_build/html');
  if (!existsSync(html)) throw new Error('Build HTML before copying exports');
  const { project } = parse(readFileSync(join(root, 'myst.yml'), 'utf8'));
  let count = 0;
  for (const { format, output } of project.exports) {
    if (!['typst', 'docx'].includes(format)) continue;
    if (!/^exports\/(?:[\w.-]+\/)*[\w.-]+\.(pdf|docx)$/.test(output) || output.split('/').includes('..')) {
      throw new Error('Invalid print output: ' + output);
    }
    const source = join(root, output);
    if (!required && !existsSync(source)) continue;
    if (!statSync(source).size) throw new Error('Empty print output: ' + output);
    const destination = join(html, output);
    mkdirSync(dirname(destination), { recursive: true });
    copyFileSync(source, destination);
    count++;
  }
  if (required && !count) throw new Error('No print editions to publish');
  writeFileSync(join(html, '.nojekyll'), '');
  console.log('Copied ' + count + ' print editions.');
}

if (import.meta.main) copyExports(process.cwd(), process.argv.includes('--required'));
