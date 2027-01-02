// Run with node --test scripts/test-myst-offline.mjs after installing Chromium.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { createServer } from 'node:http';
import test from 'node:test';
import { chromium } from 'playwright';

test('a scoped edition survives failed updates and can be replaced and removed', async t => {
  let version = 'first';
  const pageHtml = '<div class="myst-primary-sidebar-footer"></div><script src="/book/offline-download.js"></script>';
  const server = createServer((request, response) => {
    const file = request.url.slice('/book/'.length);
    if (file === 'service-worker.js' || file === 'offline-download.js') {
      const source = file === 'service-worker.js' ? file : 'download.js';
      response.setHeader('Content-Type', 'application/javascript');
      response.end(readFileSync(new URL('../packages/myst-tools/pwa/' + source, import.meta.url)));
    } else if (file === 'offline-edition.json') {
      response.end(JSON.stringify({version, bytes: 2048, files: [
        'offline-download.js', 'chapter/index.html', version === 'broken' ? 'missing' : 'index.html'
      ]}));
    } else if (file === 'missing') {
      response.writeHead(404).end();
    } else {
      response.setHeader('Content-Type', 'text/html');
      response.end(pageHtml + '<h1>' + version + '</h1>');
    }
  });
  await new Promise(resolve => server.listen(0, '127.0.0.1', resolve));
  t.after(() => server.close());
  const base = 'http://127.0.0.1:' + server.address().port + '/book/';
  const browser = await chromium.launch();
  t.after(() => browser.close());
  const page = await browser.newPage();
  page.setDefaultTimeout(8000);
  await page.goto(base);
  await page.evaluate(async () => {
    await caches.open('unrelated-book');
    await navigator.serviceWorker.register('service-worker.js');
    await navigator.serviceWorker.ready;
  });
  const click = name => page.getByRole('button', {name, exact: true}).click();
  for (version of ['first', 'broken', 'second']) {
    await click('Offline reading');
    await click(version === 'first' ? 'Download book' : 'Update download');
    await page.getByText(version === 'broken' ? /Could not finish/ : /Saved and up to date/).waitFor();
    await click('Close');
    await page.context().setOffline(true);
    await page.goto(base + 'chapter/?test=' + version);
    assert.equal(await page.locator('h1').innerText(), version === 'broken' ? 'first' : version);
    await page.context().setOffline(false);
  }
  await page.context().setOffline(true);
  await click('Offline reading');
  await click('Remove download');
  await page.getByText(/Connect and reopen/).waitFor();
  const keys = await page.evaluate(() => caches.keys());
  assert.ok(keys.includes('unrelated-book'));
  assert.deepEqual(keys.filter(key => key.startsWith('offline-book:')), ['offline-book:' + base + ':state']);
});
