import assert from 'node:assert/strict';
import { mkdtempSync, mkdirSync, writeFileSync, readFileSync, rmSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { indexEdition } from '../offline-edition.mjs';

test('offline index covers local routes and changes only with edition content', t => {
  const root = mkdtempSync(join(tmpdir(), 'edition-'));
  t.after(() => rmSync(root, { recursive: true, force: true }));
  mkdirSync(join(root, 'chapter'));
  const put = (name, body) => writeFileSync(join(root, name), body);
  const index = () => {
    indexEdition(root);
    return JSON.parse(readFileSync(join(root, 'offline-edition.json')));
  };
  put('chapter/index.html', 'one');
  put('a #.js', 'two');
  put('book.pdf', 'excluded');
  put('service-worker.js', 'excluded');
  const first = index();
  assert.equal(first.bytes, 6);
  assert.deepEqual(first.files.sort(), ['a%20%23.js', 'chapter/index.html']);
  assert.deepEqual(index(), first);
  put('chapter/index.html', 'new');
  assert.notEqual(index().version, first.version);
});
