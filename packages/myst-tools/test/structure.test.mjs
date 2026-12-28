import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join } from 'node:path';
import test from 'node:test';

const cli = new URL('../cli.mjs', import.meta.url).pathname;
const config = `version: 1
project:
  title: Book
  short_title: Book
  description: A book.
  authors: [{name: A}]
  license: MIT
  open_access: true
  github: owner/repo
  keywords: [a]
  toc:
    # A comment inside the list.
    - file: index.md

    - title: Part
      children:
        - file: content/part/one.md
  downloads:
    - file: exports/not-built.pdf
`;
const page = `---
kernelspec:
  name: python3
label: page-one
---
(sec-one)=
# One

:::{figure} ../../images/a.svg
:label: fig-a
:alt: A shape.
Caption.
:::

See [](#fig-a), [](#page-one) and [home](#start).
`;

function check(t, changes = {}, ...args) {
  const cwd = fs.mkdtempSync(join(tmpdir(), 'myst-structure-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  const files = {
    'myst.yml': config, 'SOURCES.md': '', LICENSE: '', 'images/a.svg': '', 'images/logo.svg': '',
    'index.md': '---\nkernelspec:\n  name: python3\n---\n(start)=\n# Home\n',
    'content/part/one.md': page, 'h5p/images/vendored.png': '', '.generated/images/built.png': '', ...changes
  };
  for (const [file, text] of Object.entries(files)) {
    fs.mkdirSync(dirname(join(cwd, file)), { recursive: true });
    fs.writeFileSync(join(cwd, file), text);
  }
  return spawnSync(process.execPath, [cli, 'structure', ...args], { cwd, encoding: 'utf8' });
}

test('a valid book passes without warnings', t => {
  const result = check(t);
  assert.equal(result.status, 0, result.stdout + result.stderr);
  assert.match(result.stdout, /0 warning/);
  assert.match(result.stdout, /labels are unique \(4 total\)/);
});

test('broken books fail with the reason', t => {
  for (const [changes, message] of [
    [{ 'content/part/one.md': page.replace('(#fig-a)', '(#fig-b)') }, /references resolve .*fig-b/],
    [{ 'index.md': '(sec-one)=\n(start)=\n# Home\n' }, /labels are unique .*sec-one/],
    [{ 'myst.yml': config.replace('one.md', 'two.md') }, /every toc file exists .*two\.md/],
    [{ 'content/part/one.md': page.replace('a.svg', 'b.svg') }, /referenced images exist/],
    [{ 'myst.yml': config.replace(/  license.*\n/, '') }, /required myst.yml project fields .*license/]
  ]) {
    const result = check(t, changes);
    assert.equal(result.status, 1);
    assert.match(result.stdout, new RegExp('FAILED.*' + message.source));
  }
});

test('unused images are warnings, and print rules are optional', t => {
  assert.match(check(t, { 'images/spare.svg': '' }).stdout, /warning 1 image files/);
  const table = { 'content/part/one.md': page + '\n(tbl-a)=\n**Table 1** Values\n' };
  assert.equal(check(t, table).status, 0);
  const result = check(t, table, '--print');
  assert.equal(result.status, 1);
  assert.match(result.stdout, /one\.md:17: table label targets a paragraph/);
});
