import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import { check, prepare } from '../../../config/myst/shared/media-reader.mjs';

function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'media-reader-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  const put = (path, text = '') => {
    mkdirSync(dirname(join(root, path)), { recursive: true });
    writeFileSync(join(root, path), text);
  };
  const page = (frames) => put('_build/html/index.html', `<script>navigator.serviceWorker.register('w')</script>${frames}`);
  for (const file of ['offline.html', 'service-worker.js', 'h5p/embed.html', 'h5p/content/q1/h5p.json', 'animations/wave.html']) {
    put(`_build/html/${file}`);
  }
  put('animations/wave.html');
  return { root, put, page };
}

const quiz = '<iframe loading="lazy" src="/book/h5p/embed.html?id=q1"></iframe>';
const wave = '<iframe src="/book/animations/wave.html"></iframe>';

test('accepts a complete reader and rejects missing media', t => {
  const { root, page } = fixture(t);
  page(quiz + wave);
  check(root);
  page(wave);
  assert.throws(() => check(root), /No page embeds H5P activity q1/);
  page(quiz);
  assert.throws(() => check(root), /Animation wave.html/);
  page(quiz.replace('loading="lazy" ', '') + wave);
  assert.throws(() => check(root), /lazily/);
});

test('drops stale animation output before a rebuild', t => {
  const { root, put } = fixture(t);
  put('_build/site/public/animations/old.js');
  prepare(root);
  prepare(root);
  assert.ok(!existsSync(join(root, '_build/site/public/animations')));
});
