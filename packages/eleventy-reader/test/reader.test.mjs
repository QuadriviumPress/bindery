import { test } from 'node:test';
import { strict as assert } from 'node:assert';
import { existsSync } from 'node:fs';
import { addReader, htmlTheme } from '../index.js';

test('key the OpenStax dark theme off the html element', () => {
  const css = htmlTheme('a {}\nbody.dark-mode {\n}\nbody.dark-mode .x {}');
  assert(!css.includes('body.dark-mode'));
  assert(css.includes('html.dark-mode body .x {}'));
  assert(css.includes('color-scheme: dark'));
  assert.throws(() => htmlTheme('a {}'), /dark-mode/);
});

test('each family supplies its viewer, styles and search modules', () => {
  for (const family of ['cnxml', 'latex', 'markdown']) {
    const outputs = [];
    addReader({
      addTemplate(_, css, options) {
        assert.match(css, /html.dark-mode/);
        outputs.push(options.permalink.slice(1));
      },
      addPassthroughCopy(files) {
        for (const [path, output] of Object.entries(files)) {
          if (!path.startsWith('node_modules/minisearch/')) {
            assert(existsSync(new URL('../' + path.split('/').at(-1), import.meta.url)), path);
          }
          outputs.push(output);
        }
      },
    }, family);
    for (const path of ['js/book-viewer.js', 'js/search.js', 'css/theme.css', 'css/print.css']) {
      assert(outputs.includes('assets/' + path), family + ' ' + path);
    }
  }
});
