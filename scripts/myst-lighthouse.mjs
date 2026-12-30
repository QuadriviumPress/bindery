import fs from 'node:fs';
import path from 'node:path';
import { parseArgs } from 'node:util';
import { serve } from './lib/myst-reader.cjs';
import lighthouse from 'lighthouse';
import puppeteer from 'puppeteer-core';
import { chromium } from 'playwright';

const { values, positionals } = parseArgs({ allowPositionals: true, options: {
  local: { type: 'string' },
  origin: { type: 'string', default: 'https://quadriviumpress.com/' },
  out: { type: 'string', default: 'lighthouse-results' },
  runs: { type: 'string', default: '1' },
}});
const read = file => JSON.parse(fs.readFileSync(file, 'utf8'));
const config = name => read(new URL('../config/myst/' + name + '.json', import.meta.url));
const pages = config('lighthouse');
const books = positionals.length ? positionals : Object.keys(config('profiles'));
const queue = [];
if (!/^[1-9]\d*$/.test(values.runs)) throw Error('Use a positive integer for --runs');
for (const book of books) {
  if (!Object.hasOwn(pages, book) || !pages[book].length) throw Error('Missing Lighthouse sample for ' + book);
  for (const slug of pages[book]) {
    const url = new URL('/' + book + '/' + (slug ? slug + '/' : ''), values.origin).href;
    for (let i = 1; i <= Number(values.runs); i++) queue.push({book, slug, url, i});
  }
}
fs.mkdirSync(values.out, {recursive:true});
const rows = [];
for (const {book, slug, url: remote, i} of queue) {
  const file = path.join(values.out, book + '-' + (slug || 'home') + '-' + i);
  let browser, server;
  let url = remote;
  try {
    if (values.local) {
      server = await serve(path.join(values.local, book, '_build/html'), '/' + book + '/', {gzip:true});
      url = new URL(new URL(remote).pathname, server.url).href;
    }
    browser = await puppeteer.launch({ executablePath: process.env.CHROME_PATH || chromium.executablePath() });
    const {lhr, report} = await lighthouse(url, {output:'html', logLevel:'error'}, undefined, await browser.newPage());
    if (lhr.runtimeError || lhr.finalDisplayedUrl !== url || lhr.audits['http-status-code'].score !== 1 ||
        ['performance', 'accessibility', 'best-practices', 'seo'].some(key => lhr.categories[key].score == null))
      throw Error(lhr.runtimeError?.message || 'Check status and final URL ' + lhr.finalDisplayedUrl);
    fs.writeFileSync(file + '.html', report);
    fs.writeFileSync(file + '.json', JSON.stringify(lhr));
    const score = key => Math.round(lhr.categories[key].score * 100);
    const metric = key => lhr.audits[key].numericValue;
    rows.push({book, slug, url, run:i, performance:score('performance'), accessibility:score('accessibility'),
      bestPractices:score('best-practices'), seo:score('seo'), lcpMs:Math.round(metric('largest-contentful-paint')),
      cls:+metric('cumulative-layout-shift').toFixed(3), blockingMs:Math.round(metric('total-blocking-time')),
      transferKiB:Math.round(metric('total-byte-weight') / 1024)});
    console.log(file, rows.at(-1).performance);
  } catch (error) {
    console.error(url, error.message);
    process.exitCode = 1;
  } finally { server?.close(); await browser?.close(); }
}
rows.sort((a,b)=>a.book.localeCompare(b.book) || a.slug.localeCompare(b.slug) || a.run-b.run);
fs.writeFileSync(path.join(values.out,'summary.json'), JSON.stringify(rows,null,2)+'\n');
