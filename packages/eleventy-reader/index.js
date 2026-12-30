import { readFileSync } from 'node:fs';

const root = 'node_modules/@quadriviumpress/eleventy-reader';

/**
 * theme.css keys its dark rules off <body>. The CNXML books set the class on
 * <html> before first paint, so they get the same rules keyed off that element.
 * color-scheme keeps form controls, scrollbars and the canvas in step.
 */
export function htmlTheme(css) {
  const root = `:root {
  color-scheme: light;
}

html.dark-mode {
  color-scheme: dark;
  background-color: var(--color-dark-bg-primary);
}

`;
  const dark = css.replaceAll('body.dark-mode', 'html.dark-mode body');
  const start = dark.indexOf('html.dark-mode body {');
  if (start === -1) throw new Error('theme.css has no body.dark-mode rule');
  return dark.slice(0, start) + root + dark.slice(start);
}

// Keep the public URLs stable for imports, service workers and existing links.
export function addReader(config, family) {
  if (!['cnxml', 'latex', 'markdown'].includes(family)) throw new Error('Unknown reader family');
  const viewer = family === 'cnxml' ? 'cnxml' : 'viewer';
  const files = {
    [`${root}/${viewer}.js`]: 'assets/js/book-viewer.js',
    [`${root}/print.css`]: 'assets/css/print.css',
  };
  for (const name of ['search', 'search-ui', 'icons', 'book-config']) {
    files[`${root}/${name}.js`] = `assets/js/${name}.js`;
  }
  if (family === 'cnxml') {
    const css = htmlTheme(readFileSync(new URL('theme.css', import.meta.url), 'utf8'));
    config.addTemplate('reader-theme.njk', `{% raw %}${css}{% endraw %}`, {
      permalink: '/assets/css/theme.css',
      eleventyExcludeFromCollections: true,
    });
  } else {
    files[`${root}/theme.css`] = 'assets/css/theme.css';
    files[`${root}/util.js`] = 'assets/js/util.js';
  }
  if (family === 'markdown') {
    files['node_modules/minisearch/dist/es/index.js'] = 'assets/js/vendor/minisearch.js';
  }
  config.addPassthroughCopy(files);
}
