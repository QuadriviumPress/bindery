// Offline layout smoke test for built MyST pages. See doc/myst-drift.md.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const profiles = require('../config/myst/profiles.json');
const { template } = require('../config/myst/baseline.json');
const root = path.resolve(process.argv[2] || path.join(__dirname, '../..'));
const math = path.dirname(require.resolve('katex'));
assert.equal(require('katex/package.json').version, '0.15.2', 'Match the book theme KaTeX version');

function samples(dir, name) {
  const pages = fs.readdirSync(dir).sort().filter(slug => {
    const file = path.join(dir, slug, 'index.html');
    return fs.existsSync(file) && fs.readFileSync(file, 'utf8').includes('<article');
  });
  const chapters = pages.filter(slug => /^(ch-|exp-)/.test(slug));
  assert(pages.length, `No built pages for ${name}`);
  return name === template ? chapters : [(chapters.length ? chapters : pages)[0]];
}

async function check(browser, name) {
  const dir = path.join(root, name, '_build/html');
  const page = await browser.newPage({ serviceWorkers: 'block' });
  // Use the actual server-rendered markup. Exclude hydration and external embeds.
  await page.route('**/*', async route => {
    const url = new URL(route.request().url());
    const asset = url.pathname.match(/^\/npm\/katex@0\.15\.2\/dist\/(katex\.min\.css|fonts\/[-a-zA-Z0-9_.]+)$/);
    if (asset) return route.fulfill({ path: path.join(math, asset[1]) });
    if (url.hostname !== 'reader.test') return route.abort();
    const relative = decodeURIComponent(url.pathname).replace(new RegExp('^/' + name + '/'), '');
    const file = path.join(dir, relative);
    if (!file.startsWith(dir + path.sep) || !fs.statSync(file, { throwIfNoEntry: false })?.isFile()) {
      return route.abort();
    }
    if (file.endsWith('.html')) {
      const body = fs.readFileSync(file, 'utf8').replace(/<script\b[^>]*>[\s\S]*?<\/script>/gi, '');
      return route.fulfill({ contentType: 'text/html', body });
    }
    return route.fulfill({ path: file });
  });
  const slugs = samples(dir, name);
  assert(slugs.length);
  for (const slug of slugs) {
    await page.goto(`https://reader.test/${name}/${slug}/index.html`);
    for (const width of [320, 390, 768, 1280]) {
      await page.setViewportSize({ width, height: 820 });
      for (const theme of ['light', 'dark']) {
        const result = await page.evaluate(async theme => {
          document.documentElement.className = theme;
          const article = document.querySelector('article.content');
          await document.fonts.ready;
          const styles = getComputedStyle(article);
          return {
            overflow: document.documentElement.scrollWidth - innerWidth,
            accent: styles.getPropertyValue('--qp-accent'),
            caption: styles.getPropertyValue('--qp-caption').trim(),
            font: parseFloat(styles.fontSize)
          };
        }, theme);
        const label = `${name}/${slug} ${width}px ${theme}`;
        assert(result.accent && result.font >= 16, label);
        assert.equal(result.caption, theme === 'dark' ? '#c3cedb' : '#48586b', label);
        assert.equal(result.overflow, 0, label);
      }
    }
    if (name === template) {
      const solution = page.locator('details.myst-exercise').first();
      if (await solution.count()) {
        await solution.locator('summary').click();
        assert(await solution.evaluate(el => el.open), 'Solution disclosure failed');
      }
    }
    console.log(`Passed ${name}/${slug}`);
  }
  await page.close();
}

(async () => {
  fs.accessSync(math);
  const browser = await chromium.launch();
  try {
    for (const book of [template, ...Object.keys(profiles)]) await check(browser, book);
  } finally {
    await browser.close();
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
