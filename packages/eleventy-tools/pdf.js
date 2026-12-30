// Serve the already verified output only on loopback. Each job owns its port.
import { createServer } from 'node:http';
import { spawn } from 'node:child_process';
import { once } from 'node:events';
import { basename, extname, resolve, sep } from 'node:path';
import { book } from './book.js';
import { copyFileSync, createReadStream, mkdirSync, readFileSync, statSync } from 'node:fs';

const prefix = book.canonicalPath;
const root = resolve('_site');
const markdown = book.family === 'markdown';
const json = name => JSON.parse(readFileSync(name, 'utf8'));
const pad = n => String(n).padStart(2, '0');
const names = markdown
  ? json('summary.json').flatMap(chapter => {
      const stem = 'chapter-' + pad(chapter.chapterNumber);
      return [stem + '-intro.pdf', stem + '-complete.pdf',
        ...chapter.sections.map(s => stem + '-section-' + pad(s.sectionNumber) + '.pdf')];
    })
  : json('generated/print-manifest.json').map(entry => entry.pdfName);
if (!names.length || new Set(names).size !== names.length ||
    names.some(n => basename(n) !== n || !n.endsWith('.pdf'))) throw new Error('Invalid PDF manifest');

function check(path) {
  if (readFileSync(path).subarray(0, 5).toString() !== '%PDF-') throw new Error('Invalid PDF ' + path);
}
if (process.argv.includes('--verify')) {
  for (const name of names) check('_site/assets/pdf/' + name);
  console.log('Verified', names.length, 'published PDFs');
  process.exit(0);
}

const types = {
  '.js': 'text/javascript', '.html': 'text/html', '.css': 'text/css',
  '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.webp': 'image/webp',
};
const server = createServer((req, res) => {
  try {
    let path = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
    if (path === prefix.slice(0, -1)) path += '/';
    if (!path.startsWith(prefix)) throw new Error();
    const file = resolve(root, path.slice(prefix.length) + (path.endsWith('/') ? 'index.html' : ''));
    if (!file.startsWith(root + sep) || !statSync(file).isFile()) throw new Error();
    res.setHeader('Content-Type', types[extname(file)] || 'application/octet-stream');
    createReadStream(file).on('error', () => res.destroy()).pipe(res);
  } catch {
    res.writeHead(404).end();
  }
});
server.listen(0, '127.0.0.1');
await once(server, 'listening');
try {
  const url = 'http://127.0.0.1:' + server.address().port + prefix.slice(0, -1);
  const start = Date.now();
  // College Physics prints sections separately, so it keeps its own generator.
  const script = markdown ? 'scripts/generate-pdf-parallel.js' : import.meta.dirname + '/print.js';
  const child = spawn(process.execPath, [script, '--base-url', url],
    { stdio: 'inherit', env: { ...process.env, BOOK_PDF_URL: url } });
  const [code] = await once(child, 'exit');
  if (code !== 0) throw new Error('PDF generator failed');
  for (const name of names) {
    const path = 'pdf-output/' + name;
    if (statSync(path).mtimeMs < start - 1000) throw new Error('Stale PDF ' + path);
    check(path);
  }
  mkdirSync('assets/pdf', { recursive: true });
  for (const name of names) copyFileSync('pdf-output/' + name, 'assets/pdf/' + name);
} finally {
  server.close();
}
