// Exercise the actual book CSS and animation modules without network requests.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { chromium } = require('playwright');
const profiles = require('../config/myst/profiles.json');

async function check(browser, name, profile) {
  const root = path.resolve(__dirname, '../..', name);
  const page = await browser.newPage({ reducedMotion: 'reduce', viewport: { width: 420, height: 450 } });
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin !== 'https://book.test' || !url.pathname.startsWith('/animations/')) return route.abort();
    return route.fulfill({ path: path.join(root, url.pathname) });
  });
  const css = fs.readFileSync(path.join(root, profile.stylesheet || 'css/custom.css'), 'utf8');
  const types = profile.media.filter(type => type !== 'export');
  // Audio keeps its download link visible on screen and in print.
  const classes = type => type === 'audio' ? ['audio-player', 'audio-link'] :
    [`${type}-frame`, `${type}-${type === 'h5p' ? 'fallback' : 'placeholder'}`];
  const fixture = types.map(type => classes(type).map(name => `<div class="${name}"></div>`).join(''));
  await page.setContent(`<style>${css}</style>${fixture.join('')}`);
  for (const media of ['screen', 'print']) {
    await page.emulateMedia({ media });
    const displays = await page.locator('div').evaluateAll(nodes => nodes.map(n => getComputedStyle(n).display));
    const expected = types.flatMap(type => media === 'print' ? ['none', 'block'] :
      ['block', type === 'audio' ? 'block' : 'none']);
    assert.deepEqual(displays, expected, name);
  }
  await page.emulateMedia({ media: 'screen' });
  // Modern Physics also includes non-looping derivations with different controls.
  const files = !types.includes('animation') ? [] : name === 'modernPhysics' ? ['ch01-ether-race.html'] :
    fs.readdirSync(path.join(root, 'animations')).filter(file => file.endsWith('.html'));
  for (const file of files) {
    await page.goto('https://book.test/animations/' + file);
    const button = page.locator('.anim-toggle').first();
    assert.equal(await button.textContent({ timeout: 5000 }), 'Play', file);
    await button.click();
    assert.equal(await button.textContent(), 'Pause', file);
    await button.click();
    assert.deepEqual(errors, [], file);
  }
  console.log(`${name} passed screen and print checks and ${files.length} playback checks`);
  await page.close();
}

(async () => {
  const browser = await chromium.launch();
  try {
    for (const [name, profile] of Object.entries(profiles)) {
      if (profile.media) await check(browser, name, profile);
    }
  } finally {
    await browser.close();
  }
})();
