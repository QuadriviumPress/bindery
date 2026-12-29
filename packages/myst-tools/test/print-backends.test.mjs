import test from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawnSync } from 'node:child_process';
import { copyExports } from '../copy-exports.mjs';

function fixture(t) {
  const root = mkdtempSync(join(tmpdir(), 'print-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  return root;
}

test('local previews allow missing editions, deployment requires all configured outputs', t => {
  const root = fixture(t);
  const put = (path, data) => writeFileSync(join(root, path), data);
  mkdirSync(join(root, 'exports/chapters'), { recursive: true });
  mkdirSync(join(root, '_build/html'), { recursive: true });
  put('myst.yml', 'project:\n  exports:\n    - {format: typst, output: exports/book.pdf}\n    - {format: docx, output: exports/chapters/one.docx}');
  put('exports/book.pdf', 'pdf');
  put('exports/old.pdf', 'stale');
  copyExports(root);
  assert.equal(readFileSync(join(root, '_build/html/exports/book.pdf'), 'utf8'), 'pdf');
  assert.ok(!existsSync(join(root, '_build/html/exports/old.pdf')));
  assert.throws(() => copyExports(root, true), /one.docx/);
  put('exports/chapters/one.docx', 'docx');
  copyExports(root, true);
  assert.ok(existsSync(join(root, '_build/html/exports/chapters/one.docx')));
  put('myst.yml', 'project: {exports: [{format: typst, output: exports/../outside.pdf}]}');
  assert.throws(() => copyExports(root), /Invalid print output/);
});

test('notebook backend builds TeX before Word and propagates failures', t => {
  const cwd = fixture(t);
  for (const command of ['npx', 'python3']) {
    writeFileSync(join(cwd, command), '#!/bin/sh\necho "$*" >>steps\nexit "${FAIL:-0}"\n', { mode: 0o755 });
  }
  const script = fileURLToPath(new URL('../build-exports.sh', import.meta.url));
  const run = (target, FAIL = '0') => spawnSync('bash', [script, '--notebook', target],
    { cwd, env: { PATH: cwd + ':' + process.env.PATH, FAIL } }).status;
  assert.equal(run('docx'), 0);
  assert.equal(run('pdf'), 0);
  assert.equal(run('all', '17'), 17);
  assert.equal(run('unknown'), 2);
  const tex = 'myst build --tex --execute\n';
  assert.equal(readFileSync(join(cwd, 'steps'), 'utf8'), tex + 'scripts/tex-to-docx.py\n' + tex + tex);
});
