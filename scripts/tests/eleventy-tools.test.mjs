import { after, test } from 'node:test';
import { strict as assert } from 'node:assert';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { verifySite } from '../../packages/eleventy-tools/index.js';
import { htmlTheme } from '../../packages/eleventy-reader/index.js';

// The remaining modules read .bindery/book.json from the working directory.
const home = process.cwd();
const folder = mkdtempSync(tmpdir() + '/book-');
mkdirSync(folder + '/.bindery');
writeFileSync(folder + '/.bindery/book.json', JSON.stringify({
  name: 'sample', family: 'latex', siteUrl: 'https://example.org/sample/',
}));
process.chdir(folder);
delete process.env.VERCEL;
const { book } = await import('../../packages/eleventy-tools/book.js');
const { configureBook, prefixUrls } = await import('../../packages/eleventy-tools/config.js');
process.chdir(home);
after(() => rmSync(folder, { recursive: true, force: true }));

test('derive every address from the catalog URL', () => {
  assert.equal(book.origin, 'https://example.org');
  assert.equal(book.baseUrl, 'https://example.org/sample');
  assert.equal(book.pathPrefix, '/sample/');
});

test('prefix only root-relative attributes', () => {
  assert.equal(prefixUrls('<a href="/x/">', '/sample/'), '<a href="/sample/x/">');
  for (const html of ['<a href="//cdn/x">', '<a href="./x">', '<a href="#x">', '<a href="https://a/b">']) {
    assert.equal(prefixUrls(html, '/sample/'), html);
  }
  assert.equal(prefixUrls('<a href="/x/">', '/'), '<a href="/x/">');
});

test('keep book overrides and passthrough paths', () => {
  const calls = [];
  const config = new Proxy({}, { get: (_, name) => (...args) => calls.push([name, ...args]) });
  const result = configureBook(config, {
    watch: ['./tex/'], passthrough: { figures: 'figures' }, templateFormats: ['md'],
  });
  assert.deepEqual(result.templateFormats, ['md']);
  assert.equal(result.pathPrefix, '/sample/');
  assert(calls.some(([name, target]) => name === 'addWatchTarget' && target === './tex/'));
  assert(calls.some(([name, map]) => name === 'addPassthroughCopy' && map.assets && map.figures));
});

test('key the OpenStax dark theme off the html element', () => {
  const css = htmlTheme('a {}\nbody.dark-mode {\n}\nbody.dark-mode .x {}');
  assert(!css.includes('body.dark-mode'));
  assert(css.includes('html.dark-mode body .x {}'));
  assert(css.includes('color-scheme: dark'));
  assert.throws(() => htmlTheme('a {}'), /dark-mode/);
});

test('reject missing media, broken results and incorrect record counts', t => {
  const site = mkdtempSync(tmpdir() + '/reader-');
  t.after(() => rmSync(site, { recursive: true, force: true }));
  mkdirSync(site + '/assets/js/vendor', { recursive: true });
  for (const asset of ['book-viewer', 'book-config', 'icons', 'search', 'search-ui', 'vendor/minisearch']) {
    writeFileSync(site + '/assets/js/' + asset + '.js', '// reader');
  }
  mkdirSync(site + '/assets/css');
  for (const style of ['theme', 'book', 'print']) {
    writeFileSync(site + '/assets/css/' + style + '.css', '/* style */');
  }
  writeFileSync(site + '/index.html', '<html></html>');
  function index(count, url) {
    writeFileSync(site + '/search_index.json', JSON.stringify({
      index: { documentCount: count, storedFields: { 0: { url } } },
    }));
  }
  index(1, '/book/index.html');
  verifySite('/book/', site);
  index(1, '/book/missing.html');
  assert.throws(() => verifySite('/book/', site), /missing.html/);
  index(2, '/book/index.html');
  assert.throws(() => verifySite('/book/', site), /count/);
  index(1, '/book/index.html');
  rmSync(site + '/assets/css/theme.css');
  assert.throws(() => verifySite('/book/', site), /theme.css/);
});
