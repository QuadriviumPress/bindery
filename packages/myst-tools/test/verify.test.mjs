import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

const source = new URL('../', import.meta.url).pathname;
const shared = fs.readFileSync(join(source, 'reading.css'), 'utf8');
const local = '\n:root { --book-accent: #123456; }\n';
const old = shared.replace('line-height: 1.7', 'line-height: 1.6');

function book(t, css) {
  const root = fs.mkdtempSync(join(tmpdir(), 'myst-tools-'));
  t.after(() => fs.rmSync(root, { recursive: true, force: true }));
  // Run a copy whose history names a made-up earlier release.
  const tools = join(root, 'tools');
  fs.cpSync(source, tools, { recursive: true });
  fs.writeFileSync(join(tools, 'reading-history.json'),
    JSON.stringify([createHash('sha256').update(old).digest('hex')]));
  const cwd = join(root, 'book');
  for (const file of ['.github/workflows/ci.yml', '.github/workflows/deploy.yml', 'pwa/service-worker.js',
    'pwa/offline.html', 'scripts/setup-pwa.mjs', 'index.md', 'css/custom.css']) {
    fs.mkdirSync(join(cwd, file, '..'), { recursive: true });
    fs.writeFileSync(join(cwd, file), file.endsWith('.css') ? css : '');
  }
  fs.writeFileSync(join(cwd, 'myst.yml'), `project:
  title: Book
  short_title: Book
  github: owner/repo
  license: MIT
  open_access: true
  toc: [{file: index.md}]
site:
  options: {style: css/custom.css}
`);
  const run = spawnSync(process.execPath, [join(tools, 'verify-myst.mjs')], { cwd, encoding: 'utf8' });
  return { run, css: fs.readFileSync(join(cwd, 'css/custom.css'), 'utf8') };
}

test('current shared styles with local rules pass untouched', t => {
  const { run, css } = book(t, shared + local);
  assert.equal(run.status, 0, run.stderr);
  assert.equal(css, shared + local);
});

test('an earlier release is updated and keeps local rules', t => {
  const { run, css } = book(t, old + local);
  assert.equal(run.status, 0, run.stderr);
  assert.match(run.stdout, /Updated the shared reading styles/);
  assert.equal(css, shared + local);
});

test('hand edits and a missing marker fail without writing', t => {
  for (const [edited, message] of [
    [shared.replace('line-height: 1.7', 'line-height: 2'), /Move local rules below/],
    [local, /missing the shared reading styles/]
  ]) {
    const { run, css } = book(t, edited);
    assert.notEqual(run.status, 0);
    assert.match(run.stderr, message);
    assert.equal(css, edited);
  }
});
