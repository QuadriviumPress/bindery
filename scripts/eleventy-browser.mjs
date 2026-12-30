import { chromium } from 'playwright';
import { readFileSync, existsSync } from 'node:fs';
import { resolve, sep } from 'node:path';
import assert from 'node:assert/strict';

const browser = await chromium.launch();
let failures = 0;
try {
  for (const book of process.argv.slice(2)) {
    const root = resolve(book, '_site');
    const prefix = '/' + book.split('/').at(-1) + '/';
    const page = await browser.newPage({ serviceWorkers: 'block' });
    page.setDefaultTimeout(5000);
    const errors = [];
    page.on('pageerror', e => errors.push(e.message));
    try {
      await page.route('**/*', async route => {
        const url = new URL(route.request().url());
        if (url.origin !== 'https://reader.test' || !url.pathname.startsWith(prefix)) { if (route.request().resourceType() === 'script') console.error(url.href); return route.abort(); }
        const file = resolve(root, decodeURIComponent(url.pathname.slice(prefix.length)) +
          (url.pathname.endsWith('/') ? 'index.html' : ''));
        if (!file.startsWith(root + sep) || !existsSync(file)) return route.fulfill({ status: 404 });
        if (file.endsWith('book-viewer.js')) await new Promise(done => setTimeout(done, 150));
        await route.fulfill({ path: file });
      });
      const records = Object.values(JSON.parse(readFileSync(root + '/search_index.json')).index.storedFields);
      const record = records.find(r => r.url.split('/').length >= 4 && /[a-z]{5}/i.test(r.title));
      const query = record.title.match(/[a-z]{5,}/i)[0];
      await page.goto('https://reader.test' + record.url.replace(/index\.html$/, ''));
      const input = page.locator('#book-search-input');
      await input.waitFor({ state: 'attached' });
      await page.evaluate(() => window.dispatchEvent(new Event('bookviewerready')));
      assert.equal(await input.count(), 1);
      await page.keyboard.press('Control+k');
      assert(await input.evaluate(el => el === document.activeElement));
      await page.keyboard.type(query);
      const link = page.locator('.search-result-link').first();
      const href = await link.getAttribute('href');
      assert(href.startsWith(prefix), href);
      assert(await page.evaluate(async url => (await fetch(url)).ok, href), href);
      await page.keyboard.press('Escape');
      const toggle = page.locator('.dark-mode-toggle').first();
      await toggle.evaluate(el => el.click());
      const dark = () => page.evaluate(() => !!document.querySelector('html.dark-mode, body.dark-mode'));
      const state = await dark();
      await page.reload();
      await toggle.waitFor({ state: 'attached' });
      assert.equal(await dark(), state);
      await page.setViewportSize({ width: 375, height: 740 });
      await page.locator('.navigation-next, .navigation-prev').first().waitFor({ state: 'attached' });
      assert.deepEqual(errors, []);
      console.log(book, 'OK', query, href);
    } catch (error) {
      failures++;
      console.error(book, error.message, errors);
    } finally {
      await page.close();
    }
  }
} finally {
  await browser.close();
}
process.exitCode = failures ? 1 : 0;
