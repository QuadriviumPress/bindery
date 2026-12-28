// Run after building a book with the simulation plugin.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const { serve } = require('./lib/myst-reader.cjs');

async function check(browser, book) {
  const dir = path.resolve(__dirname, '../../', book, '_build/html');
  const slug = fs.readdirSync(dir).find(name => {
    const file = path.join(dir, name, 'index.html');
    return fs.existsSync(file) && /<iframe[^>]*src="https:\/\/openlyceum.github.io\//.test(fs.readFileSync(file, 'utf8'));
  });
  assert(slug, 'Missing OpenLyceum chapter in ' + book);
  const prefix = '/' + book + '/';
  const html = fs.readFileSync(path.join(dir, 'index.html'), 'utf8');
  const server = await serve(dir, html.includes('href="' + prefix) ? prefix : '/');
  const page = await browser.newPage({ colorScheme: 'light', serviceWorkers: 'block' });
  try {
    const receiver = `<script>
      window.profiles = [];
      addEventListener('message', event => {
        if (event.source === parent && event.data?.type === 'openlyceum:setColorProfile') {
          window.profiles.push(event.data.profile);
        }
      });
    </script>`;
    await page.route('**/*', route => route.request().url().startsWith(server.url)
      ? route.continue() : route.fulfill({ contentType: 'text/html', body: route.request().resourceType() === 'document' ? receiver : '' }));
    await page.goto(server.url + slug + '/', { waitUntil: 'domcontentloaded' });
    const button = page.locator('.myst-theme-button:visible').first();
    const frames = () => page.frames().filter(frame => frame.url().startsWith('https://openlyceum.github.io/'));
    async function expectProfile(profile) {
      assert(frames().length);
      for (const frame of frames()) {
        await frame.waitForFunction(value => window.profiles?.at(-1) === value, profile, { timeout: 5000 });
      }
    }
    await page.waitForLoadState('load');
    await expectProfile('projector');
    await page.evaluate(async () => {
      for (const host of ['openlyceum.github.io', 'example.org']) {
        const frame = document.createElement('iframe');
        frame.id = host;
        frame.src = 'https://' + host + '/Example/?screens=1,2&locale=fr#test';
        const loaded = new Promise(resolve => frame.addEventListener('load', resolve, { once: true }));
        document.body.append(frame);
        await loaded;
      }
    });
    await expectProfile('projector');
    const documents = () => Promise.all(frames().map(frame =>
      frame.evaluate(() => [location.href, performance.timeOrigin])));
    const initial = await documents();
    await button.click();
    await expectProfile('default');
    await button.click();
    await expectProfile('projector');
    assert.deepEqual(await documents(), initial);
    const other = page.frames().find(frame => frame.url().startsWith('https://example.org/'));
    assert.deepEqual(await other.evaluate(() => window.profiles), []);
    const sources = await page.evaluate(() => ['openlyceum.github.io', 'example.org'].map(id => document.getElementById(id).src));
    const url = new URL(sources[0]);
    assert.equal(url.searchParams.get('screens'), '1,2');
    assert.equal(url.searchParams.get('locale'), 'fr');
    assert.equal(url.hash, '#test');
    assert.equal(sources[1], 'https://example.org/Example/?screens=1,2&locale=fr#test');
    console.log(book, slug, 'passed');
  } finally {
    await page.close();
    server.close();
  }
}

(async () => {
  const browser = await chromium.launch();
  try {
    for (const book of ['modernPhysics', 'opticsTextbook', 'physicsOfMusic', 'quantumMechanics']) {
      await check(browser, book);
    }
  } finally {
    await browser.close();
  }
})();
