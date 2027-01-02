import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';

const cli = new URL('../cli.mjs', import.meta.url).pathname;

test('site checks use published URLs and preserve excluded pages', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'book-site-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  function put(path, data) {
    const target = join(cwd, path);
    mkdirSync(dirname(target), { recursive: true });
    writeFileSync(target, JSON.stringify(data));
  }
  function check(message) {
    const run = spawnSync(process.execPath, [cli, 'check-site'], { cwd, encoding: 'utf8' });
    if (!message) return assert.equal(run.status, 0, run.stderr);
    assert.notEqual(run.status, 0);
    assert.match(run.stderr, message);
  }
  const config = { staticDirs: ['animations'], required: ['animations/demo.js'],
    search: { chapter: true, solutions: false } };
  put('scripts/site-check.json', config);
  put('_build/html/public.json', ['/photo.avif', '/animations/demo.js']);
  put('_build/html/build/photo.avif', 'image');
  put('_build/html/build/animations/demo.js', 'duplicate');
  check(/ENOENT.*html\/animations\/demo.js/);
  put('_build/html/animations/demo.js', 'demo');
  put('_build/html/chapter/index.html', 'chapter');
  const records = [{ url: '/book/chapter#section' }];
  put('_build/html/myst.search.json', { records });
  check(/ENOENT.*solutions/);
  put('_build/html/solutions/index.html', 'answer');
  check();
  put('_build/html/myst.search.json', { records: [...records, { url: '/book/solutions/' }] });
  check(/Unexpected search visibility: solutions/);
  put('scripts/site-check.json', { maxWebBytes: 1 });
  check(/exceed 1 bytes/);
});

test('alternate theme checks the site manifest against deployed files', t => {
  const cwd = mkdtempSync(join(tmpdir(), 'book-public-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  for (const dir of ['scripts', '_build/site', '_build/html/_public']) {
    mkdirSync(join(cwd, dir), { recursive: true });
  }
  writeFileSync(join(cwd, 'scripts/site-check.json'), JSON.stringify({
    staticFiles: ['player.html'], required: ['player.html']
  }));
  writeFileSync(join(cwd, '_build/site/public.json'), '["/figure.svg","/player.html"]');
  const run = () => spawnSync(process.execPath, [cli, 'check-site'], { cwd, encoding: 'utf8' });
  assert.match(run().stderr, /ENOENT.*_public\/figure.svg/);
  writeFileSync(join(cwd, '_build/html/_public/figure.svg'), '<svg/>');
  assert.match(run().stderr, /ENOENT.*html\/player.html/);
  writeFileSync(join(cwd, '_build/html/player.html'), '<audio></audio>');
  assert.equal(run().status, 0);
});
