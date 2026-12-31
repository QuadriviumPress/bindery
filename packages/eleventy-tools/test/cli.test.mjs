import { test } from 'node:test';
import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdirSync, mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const cli = fileURLToPath(new URL('../cli.js', import.meta.url));
function fixture(t, family, failStep = '') {
  const cwd = mkdtempSync(join(tmpdir(), 'eleventy-cli-'));
  t.after(() => rmSync(cwd, { recursive: true, force: true }));
  mkdirSync(join(cwd, '.bindery'));
  mkdirSync(join(cwd, 'scripts'));
  writeFileSync(join(cwd, '.bindery/book.json'), JSON.stringify({
    family, siteUrl: 'https://example.org/sample/',
  }));
  writeFileSync(join(cwd, 'scripts/verify-site.mjs'), 'console.log("verify-site")');
  const npm = join(cwd, 'npm.cjs');
  writeFileSync(npm, `
    if (process.argv[2] !== 'run') process.exit(2);
    console.log(process.argv[3]);
    if (process.argv[3] === process.env.FAIL_STEP) process.exit(7);
  `);
  return (...args) => spawnSync(process.execPath, [cli, ...args], {
    cwd, encoding: 'utf8', env: { ...process.env, npm_execpath: npm, FAIL_STEP: failStep },
  });
}

test('help and invalid commands need no checkout', () => {
  const run = (...args) => spawnSync(process.execPath, [cli, ...args], { encoding: 'utf8' });
  assert.match(run('--help').stdout, /eleventy-tools/);
  assert.equal(run('unknown').status, 2);
  assert.equal(run('pdf', '--verfy').status, 2);
});

for (const family of ['cnxml', 'latex', 'markdown']) {
  test(family + ' preserves build and verification order', t => {
    const run = fixture(t, family);
    const result = run(family === 'cnxml' ? 'release' : 'check');
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(result.stdout.trim().split(/\r?\n/), family === 'markdown'
      ? ['book:audit', 'build', 'generate:search-index', 'verify']
      : ['book:audit', 'update:vendor', 'build', 'verify', 'verify-site']);
  });
}

test('failed build stops release and returns its exit code', t => {
  const result = fixture(t, 'latex', 'build')('release');
  assert.equal(result.status, 7);
  assert.equal(result.stdout.trim().split(/\r?\n/).at(-1), 'build');
});
