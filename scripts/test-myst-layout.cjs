// Hydrated reader and PWA regression checks. See doc/myst-drift.md.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { parseArgs } = require('node:util');
const { chromium } = require('playwright');
const { PNG } = require('pngjs');
const { serve } = require('./lib/myst-reader.cjs');
const profiles = require('../config/myst/profiles.json');
const { template } = require('../config/myst/baseline.json');
const { values: opts, positionals } = parseArgs({ allowPositionals: true, options: {
  book: { type: 'string' }, dir: { type: 'string' }, output: { type: 'string' }, baseline: { type: 'string' },
  pages: { type: 'boolean' }
}});
const root = path.resolve(positionals[0] || path.join(__dirname, '../..'));
// Only serve the theme's exact CSS and fonts. Never evaluate the fixture's JavaScript.
const math = path.dirname(require.resolve('katex'));
const themeCSS = path.join(__dirname, 'fixtures/katex-0.15.2/katex.min.css');
const read = file => fs.readFileSync(file, 'utf8');
const failures = [];

function samples(dir, name) {
  const pages = [], embeds = {};
  let solution;
  for (const slug of fs.readdirSync(dir).sort()) {
    const file = path.join(dir, slug, 'index.html');
    if (!fs.existsSync(file)) continue;
    const html = read(file);
    if (!html.includes('<article')) continue;
    pages.push(slug);
    if (/<details[^>]*myst-exercise/.test(html)) solution ??= slug;
    for (const [, src, type] of html.matchAll(/<iframe[^>]*src="([^"]*?\/(animations|h5p)\/[^"]+)"/g)) {
      if (!src.startsWith('http')) embeds[type] ??= { slug, src };
    }
  }
  const content = path.join(dir, 'h5p/content');
  if (fs.existsSync(content) && fs.readdirSync(content).some(id => fs.existsSync(path.join(content, id, 'h5p.json')))) {
    assert(embeds.h5p, 'Published H5P activities have no chapter embed');
  }
  const chapters = pages.filter(slug => /^(ch-|exp-)/.test(slug));
  assert(pages.length, 'No built articles');
  if (name === template) assert(solution, 'Missing example solution');
  return { pages: name === template ? chapters : [chapters[0] || pages[0]], solution, embeds };
}

async function snapshot(page, key) {
  if (!opts.output) return;
  const file = path.join(opts.output, key + '.png');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const image = await page.screenshot({ path: file, animations: 'disabled', caret: 'hide',
    mask: [page.locator('iframe:visible, video:visible, canvas:visible')] });
  if (!opts.baseline) return;
  const expected = path.join(opts.baseline, key + '.png');
  if (!fs.existsSync(expected)) return failures.push('Missing baseline ' + key);
  const a = PNG.sync.read(fs.readFileSync(expected)), b = PNG.sync.read(image);
  assert(a.width === b.width && a.height === b.height, key + ' dimensions changed');
  let changed = 0;
  for (let i = 0; i < b.data.length; i += 4) {
    if ([0, 1, 2].some(c => Math.abs(a.data[i+c] - b.data[i+c]) > 32)) {
      changed++;
      b.data.set([255, 0, 90, 255], i);
    } else b.data[i+3] = 70;
  }
  const ratio = changed / (b.width * b.height);
  if (ratio > 0.02) {
    failures.push(key + ': ' + (100 * ratio).toFixed(2) + '% pixels changed');
    fs.writeFileSync(file + '.diff.png', PNG.sync.write(b));
    fs.copyFileSync(expected, file + '.before.png');
  }
}

async function open(page, url) {
  await page.goto(url, { waitUntil: 'domcontentloaded' });
  await ready(page);
}

async function ready(page) {
  await page.locator('article.content').first().waitFor();
  await page.waitForFunction(() => document.documentElement.classList.contains('light') ||
    document.documentElement.classList.contains('dark'));
}

// The theme adds parts such as the page outline after hydration, so wait until
// the article has kept the same size and text for half a second.
async function settle(page) {
  await page.evaluate(async () => {
    const state = () => {
      const article = document.querySelector('article.content');
      return [document.body.scrollHeight, innerWidth, article.innerText.length, document.querySelectorAll('nav a').length].join();
    };
    let last = state();
    for (let steady = 0, tries = 0; steady < 5 && tries < 50; tries++) {
      await new Promise(resolve => setTimeout(resolve, 100));
      const next = state();
      steady = next === last ? steady + 1 : 0;
      last = next;
    }
  });
}

async function layout(page, name, slug) {
  await page.evaluate(async () => {
    const images = [...document.querySelectorAll('article figure img')].filter(img => new URL(img.src).origin === location.origin);
    await Promise.all(images.map(img => {
      img.loading = 'eager';
      return img.decode().catch(() => { throw Error('Unreadable figure: ' + img.src); });
    }));
  });
  for (const width of [320, 390, 768, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    for (const theme of ['light', 'dark']) {
      if (!await page.locator('html.' + theme).count()) {
        await page.locator('.myst-theme-button:visible').first().click();
        await page.locator('html.' + theme).waitFor();
      }
      await settle(page);
      const issues = await page.evaluate(async theme => {
        await document.fonts.ready;
        const article = document.querySelector('article.content');
        const style = getComputedStyle(article);
        const issues = [];
        if (!style.getPropertyValue('--qp-accent') || parseFloat(style.fontSize) < 16) issues.push('reading style');
        if (style.getPropertyValue('--qp-caption').trim() !== (theme === 'dark' ? '#c3cedb' : '#48586b')) issues.push('caption palette');
        if (document.documentElement.scrollWidth > innerWidth) issues.push('page overflow');
        const equation = article.querySelector('.katex-display');
        if (equation && getComputedStyle(equation).display !== 'block') issues.push('KaTeX stylesheet unavailable');
        for (const el of article.querySelectorAll('.math-display, :has(> .katex-display), table, figure, figcaption, figure img')) {
          const box = el.getBoundingClientRect();
          if (!box.width) continue;
          if (box.left < -1 || box.right > innerWidth + 1 ||
              (el.scrollWidth > el.clientWidth + 2 && !['auto','scroll'].includes(getComputedStyle(el).overflowX))) {
            issues.push(el.tagName + ' overflow ' + el.textContent.trim().slice(0, 35));
          }
          if (el.matches('figcaption') && !el.textContent.trim() && !el.children.length) issues.push('empty caption');
        }
        return issues.slice(0, 6);
      }, theme);
      const key = name + '/' + slug + '-' + width + '-' + theme;
      if (issues.length) failures.push(key + ': ' + issues.join(', '));
      await snapshot(page, key);
    }
  }
}

async function readerHeader(page, url, slug) {
  for (const width of [320, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    await open(page, url + slug);
    const home = page.locator('.myst-home-link:visible').first();
    assert.equal(await home.evaluate(a => a.href), url);
    await home.press('Enter');
    await page.waitForURL(url);
    await page.goBack();
    await page.waitForURL(url + slug);
    await ready(page);
    const menu = page.locator('.myst-top-nav-menu-button');
    if (await menu.isVisible()) await menu.press('Enter');
    const link = name => page.getByRole('link', { name, exact: true }).first();
    assert.equal(await link('Book catalogue').getAttribute('href'), 'https://quadriviumpress.github.io/');
    const credits = link('Sources & Attribution');
    assert.equal(await credits.evaluate(a => a.href), url + 'sources');
    await credits.press('Enter');
    await page.waitForURL(url + 'sources');
    await page.locator('article h1').filter({ hasText: /source|attribution|credit/i }).first().waitFor();
    await page.goBack();
    await page.waitForURL(url + slug);
  }
}

async function navigationAndSearch(page, dir, url) {
  const link = page.locator('a.myst-footer-link:visible, a.myst-toc-item:visible');
  const index = await link.evaluateAll((links, url) => links.findIndex(a =>
    a.href.startsWith(url) && a.pathname !== location.pathname && !a.hash), url);
  assert(index >= 0, 'Missing internal navigation');
  const dest = await link.nth(index).evaluate(a => a.pathname);
  await link.nth(index).click();
  await page.waitForURL(u => u.pathname === dest);
  await page.locator('article.content').first().waitFor();
  const records = JSON.parse(read(path.join(dir, 'myst.search.json'))).records;
  const record = records.find(r => r.type === 'lvl1' && r.hierarchy.lvl1.match(/[a-z]{5}/i) &&
    new URL(r.url, url).pathname !== new URL(page.url()).pathname && new URL(r.url, url).pathname !== new URL(url).pathname);
  assert(record, 'No searchable destination');
  const word = record.hierarchy.lvl1.match(/[a-z]{5,}/i)[0];
  await page.locator('.myst-search-bar:visible').first().click();
  const input = page.locator('.myst-search-input:visible').first();
  await input.fill(word);
  await input.press('Enter');
  const result = page.locator('[role=dialog] a[href]:visible').first();
  await result.waitFor();
  const target = new URL(await result.getAttribute('href'), url);
  assert(target.href.startsWith(url), 'Search left book scope');
  await result.click();
  await page.waitForURL(u => u.pathname === target.pathname);
  await page.locator('article.content').first().waitFor();
}

async function interactions(page, url, sample, profile) {
  if (sample.solution) {
    await open(page, url + sample.solution);
    const details = page.locator('details.myst-exercise').first();
    const before = await details.evaluate(el => el.open);
    await details.locator('summary').first().click();
    assert.notEqual(await details.evaluate(el => el.open), before, 'Solution failed to toggle');
  }
  if (profile.capabilities.includes('animations')) assert(sample.embeds.animations, 'Missing animation');
  for (const [type, {slug, src}] of Object.entries(sample.embeds)) {
    await open(page, url + slug);
    const frame = page.locator('iframe[src*="' + src.split('/').pop().split('&')[0] + '"]').first();
    await frame.scrollIntoViewIfNeeded();
    if (type === 'animations') {
      await frame.contentFrame().locator('canvas, svg').first().waitFor();
      const toggle = frame.contentFrame().locator('button.anim-toggle').first();
      const label = await toggle.innerText();
      await toggle.click();
      assert.notEqual(await toggle.innerText(), label, 'Animation control did not respond');
    } else {
      await frame.contentFrame().frameLocator('#h5p-container iframe').first().locator('.h5p-content').first().waitFor();
    }
    console.log('Checked', type, slug);
  }
}

async function offline(page, server, slug) {
  const url = server.url + slug;
  await open(page, url);
  await page.waitForFunction(() => navigator.serviceWorker.controller !== null);
  assert.equal(await page.evaluate(async () => (await navigator.serviceWorker.ready).scope), server.url);
  server.update();
  await page.evaluate(async () => {
    const registration = await navigator.serviceWorker.ready;
    const previous = navigator.serviceWorker.controller;
    window.workerChanged = false;
    navigator.serviceWorker.addEventListener('controllerchange', () => window.workerChanged = navigator.serviceWorker.controller !== previous, { once: true });
    await registration.update();
  });
  await page.waitForFunction(() => window.workerChanged);
  await page.reload();
  await page.waitForFunction(async () => !!await caches.match(location.href));
  const heading = await page.locator('article h1').first().innerText();
  await page.context().setOffline(true);
  assert((await page.reload()).fromServiceWorker(), 'No cached chapter');
  assert.equal(await page.locator('article h1').first().innerText(), heading);
  assert((await page.goto(server.url + 'never-visited-qp-test')).fromServiceWorker());
  assert.match(await page.locator('body').innerText(), /offline/i);
}

async function check(browser, name) {
  const dir = opts.dir || path.join(root, name, '_build/html');
  const sample = samples(dir, name);
  const server = await serve(dir, opts.pages ? '/' + name + '/' : '/');
  const context = await browser.newContext({ reducedMotion: 'reduce', colorScheme: 'light' });
  const page = await context.newPage();
  page.setDefaultTimeout(12000);
  try {
    await context.route('https://**/*', route => {
      const asset = new URL(route.request().url()).pathname.match(/^\/npm\/katex@0\.15\.2\/dist\/(katex\.min\.css|fonts\/[-a-zA-Z0-9_.]+)$/);
      return asset ? route.fulfill({ path: asset[1] === 'katex.min.css' ? themeCSS : path.join(math, asset[1]) }) : route.abort();
    });
    for (const slug of sample.pages) {
      await open(page, server.url + slug);
      await layout(page, name, slug);
    }
    await readerHeader(page, server.url, sample.pages[0]);
    await navigationAndSearch(page, dir, server.url);
    await interactions(page, server.url, sample, profiles[name] || {capabilities: []});
    await offline(page, server, sample.pages[0]);
    console.log('Completed', name);
  } catch (error) {
    if (opts.output) await page.screenshot({ path: path.join(opts.output, name, 'failure.png'), timeout: 3000 }).catch(() => {});
    throw error;
  } finally {
    await context.close();
    server.close();
  }
}

(async () => {
  const books = [template, ...Object.keys(profiles)];
  assert(!opts.dir || opts.book, '--dir requires --book');
  if (opts.book) assert(books.includes(opts.book), 'Unknown MyST book');
  assert(!opts.baseline || (opts.output && path.resolve(opts.baseline) !== path.resolve(opts.output)));
  const fonts = path.join(math, 'fonts');
  const hash = require('node:crypto').createHash('sha256');
  for (const file of fs.readdirSync(fonts).sort()) hash.update(fs.readFileSync(path.join(fonts, file)));
  assert.equal(hash.digest('hex'), 'e64398a58bcd00bdfdd37e9faceff293923352e7e74e00a98fdaae7de79e5fac',
    'KaTeX fonts differ from the MyST theme fixture');
  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'] });
  try {
    for (const name of opts.book ? [opts.book] : books) {
      try { await check(browser, name); }
      catch (error) { failures.push(name + ': ' + error.stack); }
    }
  } finally { await browser.close(); }
  if (failures.length) throw Error(failures.join('\n'));
})().catch(error => { console.error(error); process.exitCode = 1; });
