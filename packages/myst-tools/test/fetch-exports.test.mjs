import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, readFileSync, readdirSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';

for (const mode of ['single', 'complete', 'fallback', 'partial']) {
  test(`fetch exports handles ${mode} sets`, t => {
    const cwd = mkdtempSync(join(tmpdir(), 'fetch-exports-'));
    t.after(() => rmSync(cwd, { recursive: true, force: true }));
    writeFileSync(join(cwd, 'gh'), `#!/usr/bin/env bash
set -eu
if [[ "$2" == list ]]; then echo 42; exit; fi
source=$1
while [[ "$1" != --dir ]]; do shift; done
mkdir -p "$2"
echo "$source" > "$2/book.pdf"
if [[ "$MODE" == partial || ( "$MODE" == fallback && "$source" == run ) ]]; then exit; fi
echo "$source" > "$2/book.docx"
if [[ "$MODE" != single ]]; then echo "$source" > "$2/book-student.pdf"; fi
`, { mode: 0o755 });
    const script = join(import.meta.dirname, '../fetch-exports.sh');
    const result = spawnSync('bash', [script, 'book', ...(mode === 'single' ? ['--single'] : [])], {
      cwd, encoding: 'utf8',
      env: { PATH: cwd + ':' + process.env.PATH, MODE: mode, GITHUB_REPOSITORY: 'test/book' },
    });
    assert.equal(result.status, 0, result.stderr);
    const files = readdirSync(join(cwd, 'exports'));
    assert.equal(files.length, mode === 'partial' ? 0 : mode === 'single' ? 2 : 3);
    for (const file of files) {
      assert.equal(readFileSync(join(cwd, 'exports', file), 'utf8').trim(), mode === 'fallback' ? 'release' : 'run');
    }
  });
}
