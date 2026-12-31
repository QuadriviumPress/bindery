const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { checkDownloads } = require('../build/check-downloads');

test('download links must lead to published files', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'optics-downloads-'));
  const page = href => fs.writeFileSync(path.join(root, 'downloads/index.html'), `<a href="${href}">PDF</a>`);
  try {
    fs.mkdirSync(path.join(root, 'downloads'));
    fs.mkdirSync(path.join(root, 'exports'));
    fs.writeFileSync(path.join(root, 'exports/a.pdf'), 'pdf');
    page('/book/exports/a.pdf');
    assert.equal(checkDownloads(root, '/book'), 1);
    page('../exports/a.pdf');
    assert.equal(checkDownloads(root, '/book'), 1);
    // The path that returned 404 on the live site.
    page('/book/downloads/exports/a.pdf');
    assert.throws(() => checkDownloads(root, '/book'), /Broken download links/);
    page('/exports/a.pdf');
    assert.throws(() => checkDownloads(root, '/book'), /Broken download links/);
    page('/book/exports/a.txt');
    assert.throws(() => checkDownloads(root, '/book'), /No links/);
  } finally {
    fs.rmSync(root, { recursive: true, force: true });
  }
});
