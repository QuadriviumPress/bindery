// The shared typography rules must catch real faults and ignore accent colors.
const assert = require('node:assert/strict');
const { chromium } = require('playwright');
const { typography } = require('../test-myst-layout.cjs');

const text = 'A sentence that is long enough to count as an ordinary paragraph of body text in a chapter.';
const html = css => `<style>article{font:18px/1.7 serif}h1{font-size:36px}h2{font-size:28px}h3{font-size:22px}
  figcaption{font-size:16px;width:200px}${css}</style><article><h1>A</h1><p>${text}</p><h2>B</h2><h3>C</h3>
  <figure><figcaption>${text}</figcaption></figure></article>`;
(async () => {
  const browser = await chromium.launch();
  try {
    const page = await browser.newPage();
    for (const [css, expected] of [
      ['', null],
      ['article{--qp-accent:red}h2{color:purple}a{color:green}', null],
      ['figcaption{height:20px;overflow:hidden}', /^clipped caption/],
      ['figcaption{font-size:10px}', /^small caption/],
      ['h3{font-size:40px}', /^H3 is larger than H2/],
      ['p{line-height:1.1}', /^body line spacing/]
    ]) {
      await page.setContent(html(css));
      const issues = await page.evaluate(`(${typography})(document.querySelector('article'))`);
      if (expected) assert(issues.length === 1 && expected.test(issues[0]), css + ' -> ' + issues);
      else assert.deepEqual(issues, []);
    }
    console.log('Typography rules OK');
  } finally { await browser.close(); }
})().catch(error => { console.error(error); process.exitCode = 1; });
