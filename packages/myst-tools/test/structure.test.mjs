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

test('defects that book verifiers used to catch still fail', t => {
  const add = text => ({ 'content/part/one.md': page + text });
  const other = '(two)=\n# Two parts\n';
  for (const [changes, message] of [
    [add('\n![Shape](/images/none.svg)\n'), /referenced images exist .*none\.svg/],
    [add('\n![](/images/a.svg)\n'), /alt text/],
    [add('\n```{figure} /images/a.svg\n:alt:\nA caption is not alt text.\n```\n'), /alt text/],
    [add('\n~~~{figure} /images/a.svg\n~~~\n'), /alt text/],
    [add('\n[x](/content/part/none.md)\n'), /local files resolve/],
    [{ ...add('\n[x](two.md#three)\n'), 'content/part/two.md': other }, /local files resolve .*three/],
    [add('\nText[^1]\n'), /markers have definitions/],
    [add('\n[^1]: Note.\n'), /definitions are used/],
    [add('\n:::{note}\nOpen.\n'), /fences are balanced .*never closed/],
    [add('\nClosed.\n::::\n'), /fences are balanced .*no opener/],
    [add('\n$$\nx \\label{eq-a}\n$$\n\n$$\ny\n$$ (eq-a)\n'), /labels are unique .*eq-a/],
    [add('\n{numref}`Figure %s <fig-z>` and {ref}`fig-a`\n'), /references resolve .*fig-z/],
    [add('\n````{solution} ex-none\nAnswer.\n````\n'), /references resolve .*ex-none/],
    [add('\nBad \u0001 character\n'), /conversion artifacts .*control/],
    [{ 'chapters/lost.md': '# Lost\n' }, /content folders is in the toc .*lost/],
    [{ 'index.md': '---\ntitle: One: Two\n---\n(start)=\n# Home\n' }, /frontmatter is valid YAML/]
  ]) {
    const result = check(t, changes);
    assert.equal(result.status, 1, message + result.stdout);
    assert.match(result.stdout, new RegExp('FAILED.*' + message.source));
  }
});

test('valid markup is not mistaken for a defect', t => {
  const text = `
$$
E = mc^2 \\label{eq-a}
$$

$$
F = ma
$$ (eq-b)

See [1](#eq-a), [](#eq-b), [two](two.md#two), [parts](two.md#two-parts) and [built](/exports/book.pdf).
Joined math $a$$b$ then a note[^n]. Brackets $[Fe](aq)$ and \`[code](none.md)\` are not links.

[^n]: A note.

\`\`\`\`\`{figure}
:label: fig-grid

![One panel](/images/a.svg)
\`\`\`\`\`

1.  \`\`\`python
    values[0](none.md)
    \`\`\`

:::{warning} \`name\` is code
Text.
:::

\`\`\`\`markdown
\`\`\`{figure} example.png
\`\`\`
\`\`\`\`

\`\`\`{figure} "/images/a.svg"
---
alt: A shape
name: fig-yaml
---
\`\`\`
`.replace('"/images/a.svg"', '/images/a.svg');
  const result = check(t, { 'content/part/one.md': page + text, 'content/part/two.md': '(two)=\n# Two parts\n' });
  assert.equal(result.status, 0, result.stdout + result.stderr);
  assert.match(result.stdout, /0 warning/);
});

test('the print edition follows the site chapters', t => {
  const book = (site, print) => check(t, {
    'chapters/a.md': '# A\n', 'chapters/b.md': '# B\n',
    'myst.yml': config.replace('    # A comment inside the list.\n', site.map(name => `    - file: chapters/${name}.md\n`).join('')) +
      '  exports:\n    - id: book\n      format: pdf\n      articles:\n        - {title: Part, level: -1}\n' +
      print.map(name => `        - file: chapters/${name}.md\n`).join('')
  });
  assert.equal(book(['a', 'b'], ['a', 'b']).status, 0);
  assert.match(book(['a', 'b'], ['a']).stdout, /FAILED .*b\.md is not printed/);
  assert.match(book(['a', 'b'], ['b', 'a']).stdout, /FAILED .*in order/);
});

test('unused images are warnings, and print rules are optional', t => {
  assert.match(check(t, { 'images/spare.svg': '' }).stdout, /warning every image is used .*spare/);
  assert.equal(check(t, { 'images/spare.svg': '' }, '--no-unused-images').status, 1);
  assert.equal(check(t, { 'content/part/one.md': page + '\n[^1]: Note.\n' }, '--allow-unused-footnotes').status, 0);
  assert.notEqual(check(t, {}, '--unknown').status, 0);
  const table = { 'content/part/one.md': page + '\n(tbl-a)=\n**Table 1** Values\n' };
  assert.equal(check(t, table).status, 0);
  const result = check(t, table, '--print');
  assert.equal(result.status, 1);
  assert.match(result.stdout, /one\.md:\d+: table label targets a paragraph/);
});
