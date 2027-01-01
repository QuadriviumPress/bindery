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
  reviews: { type: 'boolean' }, accessibility: { type: 'boolean' }, pages: { type: 'boolean' }
}});
const root = path.resolve(positionals[0] || path.join(__dirname, '../..'));
// Only serve the theme's exact CSS and fonts. Never evaluate the fixture's JavaScript.
const math = path.dirname(require.resolve('katex'));
const themeCSS = path.join(__dirname, 'fixtures/katex-0.15.2/katex.min.css');
const read = file => fs.readFileSync(file, 'utf8');
const failures = [];
// Components to photograph wherever they fall on a page. The first page that has one is the sample.
const COMPONENTS = {
  equation: { marker: /class="[^"]*katex-display/, selector: '.math-display, :has(> .katex-display)' },
  table: { marker: /<table/, selector: 'table' },
  caption: { marker: /<figcaption/, selector: 'figure:has(figcaption)' },
  activity: { marker: /class="[^"]*myst-exercise/, selector: '.myst-exercise' }
};

function samples(dir, name) {
  const pages = [], embeds = {}, components = {};
  let solution;
  for (const slug of fs.readdirSync(dir).sort()) {
    const file = path.join(dir, slug, 'index.html');
    if (!fs.existsSync(file)) continue;
    const html = read(file);
    if (!html.includes('<article')) continue;
    pages.push(slug);
    if (/<details[^>]*myst-exercise/.test(html)) solution ??= slug;
    for (const [kind, { marker }] of Object.entries(COMPONENTS)) {
      if (/^(ch-|exp-)/.test(slug) && marker.test(html)) components[kind] ??= slug;
    }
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
  for (const [kind, slug] of Object.entries(profiles[name]?.visualSamples ?? {})) {
    assert(pages.includes(slug), 'Unknown visual sample ' + slug);
    components[kind] = slug;
  }
  return { pages: name === template ? chapters : [chapters[0] || pages[0]], solution, embeds, components };
}

async function snapshot(page, key, target = page) {
  if (!opts.output) return;
  const file = path.join(opts.output, key + '.png');
  fs.mkdirSync(path.dirname(file), { recursive: true });
  const image = await target.screenshot({ path: file, animations: 'disabled', caret: 'hide',
    mask: [page.locator('iframe:visible, video:visible, canvas:visible')] });
  if (!opts.baseline) return;
  const expected = path.join(opts.baseline, key + '.png');
  if (!fs.existsSync(expected)) return failures.push('Missing baseline ' + key);
  const a = PNG.sync.read(fs.readFileSync(expected)), b = PNG.sync.read(image);
  if (a.width !== b.width || a.height !== b.height) {
    fs.copyFileSync(expected, file + '.before.png');
    return failures.push(key + ': size changed from ' + a.width + 'x' + a.height + ' to ' + b.width + 'x' + b.height);
  }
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

// React attaches a fiber to each server-rendered element that it hydrates. The
// payload may be in a separate script, so static HTML alone is not enough.
async function hydrated(page) {
  await page.waitForFunction(() => {
    const heading = document.querySelector('article.content h1');
    return heading && Object.keys(heading).some(key => key.startsWith('__reactFiber$'));
  });
}

async function setTheme(page, theme) {
  if (await page.locator('html.' + theme).count()) return;
  await page.locator('.myst-theme-button:visible').first().click();
  await page.locator('html.' + theme).waitFor();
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
      await setTheme(page, theme);
      await settle(page);
      const issues = await page.evaluate(async theme => {
        await document.fonts.ready;
        const article = document.querySelector('article.content');
        const style = getComputedStyle(article);
        const issues = [];
        if (!style.getPropertyValue('--qp-accent') || parseFloat(style.fontSize) < 16) issues.push('reading style');
        if (style.getPropertyValue('--qp-caption').trim() !== (theme === 'dark' ? '#c3cedb' : '#48586b')) issues.push('caption palette');
        if (document.documentElement.scrollWidth > innerWidth) issues.push('page overflow');
        const sidebar = document.querySelector('.myst-primary-sidebar-pointer')?.getBoundingClientRect();
        if (innerWidth >= 1280 && sidebar?.width) {
          for (const block of article.querySelectorAll(':scope > :is(h1, p)')) {
            const box = block.getBoundingClientRect();
            if (box.width && box.left < sidebar.right) {
              issues.push('primary sidebar overlaps article text');
              break;
            }
          }
        }
        issues.push(...window.qpTypography(article));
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

// Shared typography rules. Accent colors, notation and widgets are free to vary.
function typography(article) {
  const issues = [], size = el => parseFloat(getComputedStyle(el).fontSize);
  const body = size(article);
  const paragraph = [...article.querySelectorAll(':scope > p')].find(p => p.textContent.trim().length > 80);
  if (paragraph) {
    const ratio = parseFloat(getComputedStyle(paragraph).lineHeight) / size(paragraph);
    if (ratio < 1.5 || ratio > 1.9) issues.push('body line spacing ' + ratio.toFixed(2));
  }
  const levels = ['h1', 'h2', 'h3', 'h4'].map(tag => [...article.querySelectorAll(tag)].find(h => h.getBoundingClientRect().width))
    .filter(Boolean).map(h => [h.tagName, size(h)]);
  for (let i = 1; i < levels.length; i++) {
    if (levels[i][1] > levels[i - 1][1] + 0.5) issues.push(levels[i][0] + ' is larger than ' + levels[i - 1][0]);
  }
  for (const caption of article.querySelectorAll('figcaption')) {
    const text = caption.textContent.trim();
    if (text && size(caption) < Math.min(14, body)) issues.push('small caption ' + text.slice(0, 35));
    if (caption.scrollHeight > caption.clientHeight + 2 && getComputedStyle(caption).overflowY !== 'visible') {
      issues.push('clipped caption ' + text.slice(0, 35));
    }
  }
  return issues;
}

// Compare whole components below the first screen, where viewport images cannot reach.
async function components(page, url, name, samples) {
  for (const [kind, slug] of Object.entries(samples)) {
    await open(page, url + slug);
    await settle(page); // Hydration can replace elements and ignore early clicks.
    // The longest example shows the most: scrolling, wrapping and breaks. Select it with the
    // browser's own engine, because Playwright's :has() takes minutes on a long chapter.
    const found = await page.evaluate(selector => {
      const fits = [...document.querySelector('article.content').querySelectorAll(selector)].filter(el => {
        const box = el.getBoundingClientRect();
        // Content in a closed dropdown still reports a size.
        return el.checkVisibility({ visibilityProperty: true }) && box.width > 40 && box.height > 8 && box.height < 1600;
      });
      if (!fits.length) return false;
      fits.reduce((a, b) => b.textContent.length > a.textContent.length ? b : a).dataset.qpSample = '';
      return true;
    }, COMPONENTS[kind].selector);
    if (!found) { console.log('No visible', kind, 'on', slug); continue; }
    const target = page.locator('[data-qp-sample]');
    for (const width of [320, 1280]) {
      await page.setViewportSize({ width, height: 820 });
      for (const theme of ['light', 'dark']) {
        await setTheme(page, theme);
        await target.scrollIntoViewIfNeeded();
        await target.locator('img').evaluateAll(images => Promise.all(images.map(img => {
          img.loading = 'eager';
          return img.decode().catch(() => {});
        })));
        await settle(page);
        await snapshot(page, [name, kind, slug, width, theme].join('-').replace(name + '-', name + '/'), target);
      }
    }
  }
}

// A link reached by keyboard must have a visible outline in both themes.
async function focusRing(page, url, slug) {
  await open(page, url + slug);
  await settle(page);
  const link = page.locator('article.content').first().locator('p a[href]:visible').first();
  if (!await link.count()) return;
  for (const theme of ['light', 'dark']) {
    await setTheme(page, theme);
    await page.keyboard.press('Tab');
    await link.focus();
    const [style, width] = await link.evaluate(el => [getComputedStyle(el).outlineStyle, parseFloat(getComputedStyle(el).outlineWidth)]);
    if (style === 'none' || width < 2) failures.push(slug + ': link has no visible focus outline in ' + theme + ' mode');
  }
}

async function readerHeader(page, url, slug) {
  for (const width of [320, 1280]) {
    await page.setViewportSize({ width, height: 820 });
    await open(page, url + slug);
    if (await page.locator('#qp-reader-performance').count()) {
      await page.getByRole('button', { name: /search/i }).first().waitFor();
      if (await page.locator('#qp-static-reader').count()) {
        assert.equal(await page.locator('script[src$="/thebe-core.min.js"]').count(), 0, 'Unneeded Thebe startup');
      }
      const toggle = page.locator('.myst-outline-collapsible').first();
      if (width === 320 && await toggle.isVisible()) {
        const initial = await toggle.getAttribute('aria-expanded');
        await toggle.press('Enter');
        assert.notEqual(await toggle.getAttribute('aria-expanded'), initial);
        await toggle.press('Enter');
        assert.equal(await toggle.getAttribute('aria-expanded'), initial);
      }
    }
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

// Exercise the hydrated reader, including components replaced by in-app navigation.
async function readerAccessibility(page, full = false) {
  await page.locator('.myst-skip-to-article[role=navigation]').first().waitFor({ state: 'attached' });
  await page.addScriptTag({ path: require.resolve('axe-core/axe.min.js') });
  const rules = ['label-content-name-mismatch', 'region'];
  const results = await page.evaluate(async ({ full, rules }) => {
    const options = full ? {} : { runOnly: rules, iframes: false };
    return (await window.axe.run(document, options)).violations
      .map(({ id, impact, nodes }) => ({ id, impact, count: nodes.length, example: nodes[0].target }));
  }, { full, rules });
  const regressions = results.filter(result => rules.includes(result.id));
  assert.deepEqual(regressions, [], 'Reader accessibility regression at ' + page.url() + ': ' + JSON.stringify(regressions));
  return results;
}

async function keyboardNavigation(page, url) {
  await open(page, url);
  const next = await page.locator('a.myst-footer-link-next').first().evaluate(a => a.href);
  await page.keyboard.press('ArrowRight');
  await page.waitForURL(next);
  await page.locator('a.myst-footer-link-prev').first().waitFor();
  await page.keyboard.press('ArrowLeft');
  await page.waitForURL(u => u.pathname.replace(/\/$/, '') === new URL(url).pathname.replace(/\/$/, ''));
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

async function quickReview(page, url) {
  await page.setViewportSize({ width: 360, height: 800 });
  await open(page, url);
  await hydrated(page);
  const cards = page.locator('article.content details.qp-review');
  assert.equal(await cards.count(), 3, 'Expected three review questions');
  for (const card of await cards.all()) {
    const summary = card.locator(':scope > summary');
    const answer = card.locator('.myst-admonition-body');
    assert((await summary.innerText()).trim().endsWith('?'));
    assert(!(await answer.isVisible()), 'Answer should start closed');
    await summary.press('Enter');
    await answer.waitFor();
    assert(await card.evaluate(el => el.scrollWidth <= el.clientWidth + 1 &&
      el.getBoundingClientRect().right <= innerWidth), 'Review overflows the viewport');
    const link = answer.getByRole('link');
    const target = new URL(await link.evaluate(a => a.href));
    assert.equal(target.origin, new URL(url).origin);
    assert(target.href.startsWith(url) && target.pathname !== new URL(url).pathname);
    const response = await page.request.get(target.href);
    assert.equal(response.status(), 200, target.href);
    await response.dispose();
    await summary.press('Space');
    await answer.waitFor({ state: 'hidden' });
  }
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
  await hydrated(page);
  assert((await page.goto(server.url + 'never-visited-qp-test')).fromServiceWorker());
  assert.match(await page.locator('body').innerText(), /offline/i);
}

// Exercise a real long chapter including its offscreen lists and display math.
async function longChapter(page, url) {
  const slug = require('../config/myst/lighthouse.json').beginningStatistics[0];
  await page.setViewportSize({ width: 412, height: 823 });
  // A missing payload must leave readable text, and a late one must still hydrate.
  let missing = true;
  await page.route('**/qp-react-stream.*', route => missing ? route.fulfill({ status: 404 }) : route.continue());
  await open(page, url + slug);
  await page.waitForTimeout(800);
  assert((await page.locator('article.content').first().innerText()).length > 1000, 'Missing chapter data blanked the page');
  missing = false;
  await hydrated(page);
  await page.unroute('**/qp-react-stream.*');
  // Check both URL forms, because hydration depends on a separate script.
  await open(page, url + slug);
  await hydrated(page);
  await open(page, url + slug + '/');
  await hydrated(page);
  await settle(page);
  const deferred = await page.evaluate(() => {
    const blocks = [...document.querySelectorAll('article.content > *')];
    return blocks.filter(el => getComputedStyle(el).contentVisibility === 'auto')
      .map(el => blocks.indexOf(el) + 1);
  });
  assert(deferred.length, 'Expected deferred chapter content');
  const equation = page.locator('article.content > div.flex.my-5.group .katex-display').last();
  const list = page.locator('article.content > ol').filter({ has: page.locator('.katex') }).last();
  for (const target of [list, equation, page.locator('article.content > h2').last()]) {
    await target.evaluate(el => el.scrollIntoView({ block: 'start' }));
    await settle(page);
    const box = await target.boundingBox();
    assert(box && box.width > 0 && box.height > 0 && box.y >= 0 && box.y < 823, 'Offscreen chapter target');
  }
  try {
    await page.emulateMedia({ media: 'print' });
    assert(await page.evaluate(indices => {
      const blocks = document.querySelectorAll('article.content > *');
      return indices.every(i => getComputedStyle(blocks[i - 1]).contentVisibility === 'visible');
    }, deferred), 'Deferred content in print');
  } finally {
    await page.emulateMedia({ media: 'screen' });
  }
}

async function check(browser, name) {
  const dir = opts.dir || path.join(root, name, '_build/html');
  const sample = opts.reviews ? null : samples(dir, name);
  const server = await serve(dir, opts.pages ? '/' + name + '/' : '/');
  const context = await browser.newContext({ reducedMotion: 'reduce', colorScheme: 'light' });
  const page = await context.newPage();
  page.setDefaultTimeout(12000);
  await page.addInitScript('window.qpTypography = ' + typography);
  try {
    await context.route('https://**/*', route => {
      const asset = new URL(route.request().url()).pathname.match(/^\/npm\/katex@0\.15\.2\/dist\/(katex\.min\.css|fonts\/[-a-zA-Z0-9_.]+)$/);
      return asset ? route.fulfill({ path: asset[1] === 'katex.min.css' ? themeCSS : path.join(math, asset[1]) }) : route.abort();
    });
    if (opts.reviews) {
      await quickReview(page, server.url);
      console.log('Reviewed', name);
      return;
    }
    for (const slug of sample.pages) {
      await open(page, server.url + slug);
      await layout(page, name, slug);
      if (opts.accessibility && slug === sample.pages[0]) {
        const results = await readerAccessibility(page, true);
        console.log('Accessibility review', name, slug, JSON.stringify(results));
        if (process.env.QUIRE_AXE_REPORT) fs.writeFileSync(process.env.QUIRE_AXE_REPORT, JSON.stringify(results));
      }
    }
    await components(page, server.url, name, sample.components);
    await focusRing(page, server.url, sample.pages[0]);
    await readerHeader(page, server.url, sample.pages[0]);
    await navigationAndSearch(page, dir, server.url);
    await keyboardNavigation(page, server.url);
    if (opts.accessibility) await readerAccessibility(page);
    await interactions(page, server.url, sample, profiles[name] || {capabilities: []});
    if (name === 'beginningStatistics' && read(path.join(dir, 'index.html')).includes('contain-intrinsic-block-size')) {
      await longChapter(page, server.url);
    }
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

if (require.main === module) (async () => {
  const books = opts.reviews ? Object.keys(profiles) : [template, ...Object.keys(profiles)];
  assert(!opts.dir || opts.book, '--dir requires --book');
  if (opts.book) assert(books.includes(opts.book), 'Unknown MyST book');
  assert(!opts.baseline || (opts.output && path.resolve(opts.baseline) !== path.resolve(opts.output)));
  const fonts = path.join(math, 'fonts');
  const hash = require('node:crypto').createHash('sha256');
  for (const file of fs.readdirSync(fonts).sort()) hash.update(fs.readFileSync(path.join(fonts, file)));
  assert.equal(hash.digest('hex'), 'e64398a58bcd00bdfdd37e9faceff293923352e7e74e00a98fdaae7de79e5fac',
    'KaTeX fonts differ from the MyST theme fixture');
  const browser = await chromium.launch({ args: ['--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1'] });
  if (opts.output) {
    fs.mkdirSync(opts.output, { recursive: true });
    fs.writeFileSync(path.join(opts.output, 'environment.json'),
      JSON.stringify({ browser: browser.version(), platform: process.platform }) + '\n');
  }
  // A new browser can move text by a pixel everywhere. That is not drift in the book.
  const made = opts.baseline && path.join(opts.baseline, 'environment.json');
  if (made && fs.existsSync(made) && JSON.parse(read(made)).browser !== browser.version()) {
    console.log('::warning::The approved images were made with browser ' + JSON.parse(read(made)).browser +
      ', and this is ' + browser.version() + '. Images were not compared. Approve a new set.');
    opts.baseline = undefined;
    if (process.env.GITHUB_OUTPUT) fs.appendFileSync(process.env.GITHUB_OUTPUT, 'outdated=true\n');
  }
  try {
    for (const name of opts.book ? [opts.book] : books) {
      try { await check(browser, name); }
      catch (error) { failures.push(name + ': ' + error.stack); }
    }
  } finally { await browser.close(); }
  if (failures.length) throw Error(failures.join('\n'));
})().catch(error => { console.error(error); process.exitCode = 1; });
module.exports = { typography, samples, COMPONENTS, keyboardNavigation };
