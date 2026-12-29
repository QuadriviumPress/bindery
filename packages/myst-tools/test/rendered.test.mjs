import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

const cli = new URL('../cli.mjs', import.meta.url).pathname;
const nodes = ['table', 'image', 'math', 'inlineMath', 'listItem'].map(type => ({ type }));

function check(t, { children = nodes, counts = {}, local } = {}) {
  const cwd = fs.mkdtempSync(join(tmpdir(), 'myst-rendered-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  for (const folder of ['source', 'scripts', '_build/site/content']) fs.mkdirSync(join(cwd, folder), { recursive: true });
  const page = { file: 'chapters/a.md', tables: 1, images: 1, math: 2, list_items: 1, ...counts };
  fs.writeFileSync(join(cwd, 'source/manifest.json'), JSON.stringify({ pages: [page] }));
  fs.writeFileSync(join(cwd, '_build/site/content/a.json'),
    JSON.stringify({ location: '/chapters/a.md', mdast: { type: 'root', children } }));
  if (local) fs.writeFileSync(join(cwd, 'scripts/verify_rendered.py'), local);
  return spawnSync(process.execPath, [cli, 'rendered'], { cwd, encoding: 'utf8' });
}

test('matching content passes, and lost content fails', t => {
  assert.equal(check(t).status, 0);
  for (const type of ['table', 'image', 'math', 'listItem']) {
    assert.notEqual(check(t, { children: nodes.filter(node => node.type !== type) }).status, 0, type);
  }
  assert.match(check(t, { children: [...nodes, { type: 'code' }] }).stderr, /rendered as code/);
  assert.match(check(t, { counts: { file: 'chapters/b.md' } }).stderr, /No rendered page/);
});

test('list items are optional, and a book can add its own assertions', t => {
  assert.equal(check(t, { counts: { list_items: undefined }, children: nodes.slice(0, 4) }).status, 0);
  assert.equal(check(t, { local: 'raise SystemExit(3)' }).status, 3);
});
