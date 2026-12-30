import { test } from 'node:test';
import { strict as assert } from 'node:assert';
import { mkdtempSync, mkdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { verifySite } from '../../packages/eleventy-tools/index.js';

test('reject missing media, broken results and incorrect record counts', t => {
  const site = mkdtempSync(tmpdir() + '/reader-');
  t.after(() => rmSync(site, { recursive: true, force: true }));
  mkdirSync(site + '/assets/js/vendor', { recursive: true });
  for (const asset of ['book-viewer', 'icons', 'search', 'search-ui', 'vendor/minisearch']) {
    writeFileSync(site + '/assets/js/' + asset + '.js', '// reader');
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
  rmSync(site + '/assets/js/icons.js');
  assert.throws(() => verifySite('/book/', site), /icons.js/);
});
