// Print the /print/<slug>/ pages of a LaTeX book with Chromium. The build
// writes generated/print-manifest.json. Output goes to pdf-output/.
import { mkdirSync, readFileSync } from 'node:fs';
import { chromium } from '@playwright/test';
import { book } from './book.js';

const flag = process.argv.indexOf('--base-url');
const baseUrl = (
  flag === -1 ? 'http://localhost:4000' + book.canonicalPath : process.argv[flag + 1]
).replace(/\/$/, '');
const manifest = JSON.parse(readFileSync('generated/print-manifest.json', 'utf8'));
mkdirSync('pdf-output', { recursive: true });

const escape = text => text.replace(/[&<>]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;' })[c]);
const line = html =>
  `<div style="font-size: 9px; width: 100%; text-align: center; color: #666;">${html}</div>`;
const options = {
  format: 'Letter',
  printBackground: true,
  margin: { top: '0.75in', bottom: '0.75in', left: '0.75in', right: '0.75in' },
  displayHeaderFooter: true,
  headerTemplate: line('<span class="title"></span>'),
  footerTemplate: line(
    escape(`${book.title} (${book.author}) — ${book.license} — `) +
      'Page <span class="pageNumber"></span> of <span class="totalPages"></span>'
  ),
};

const browser = await chromium.launch();
const queue = [...manifest];
let failed = 0;
async function worker() {
  for (let entry; (entry = queue.shift()); ) {
    const page = await browser.newPage({ viewport: { width: 1200, height: 800 } });
    try {
      await page.goto(baseUrl + entry.printUrl, { waitUntil: 'networkidle', timeout: 120000 });
      await page.evaluate(() => window.MathJax?.startup?.promise);
      await page.waitForTimeout(500); // font settling
      await page.pdf({ ...options, path: 'pdf-output/' + entry.pdfName });
      console.log(`  ✓ ${entry.pdfName} (${entry.title})`);
    } catch (error) {
      failed++;
      console.error(`  ✗ ${entry.pdfName}: ${error.message}`);
    } finally {
      await page.close();
    }
  }
}
await Promise.all(Array.from({ length: Number(process.env.MAX_CONCURRENCY || 4) }, worker));
await browser.close();
console.log(`${manifest.length - failed}/${manifest.length} chapter PDFs generated`);
process.exitCode = failed ? 1 : 0;
