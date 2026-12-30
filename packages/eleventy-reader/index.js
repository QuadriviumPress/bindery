// Keep the public URLs stable for imports, service workers and existing links.
export function addReader(config, family) {
  if (!['cnxml', 'latex', 'markdown'].includes(family)) throw new Error('Unknown reader family');
  const root = 'node_modules/@quadriviumpress/eleventy-reader';
  const viewer = family === 'cnxml' ? 'cnxml' : 'viewer';
  const files = { [`${root}/${viewer}.js`]: 'assets/js/book-viewer.js' };
  for (const name of ['search', 'search-ui', 'icons']) {
    files[`${root}/${name}.js`] = `assets/js/${name}.js`;
  }
  if (family === 'markdown') {
    files['node_modules/minisearch/dist/es/index.js'] = 'assets/js/vendor/minisearch.js';
  }
  config.addPassthroughCopy(files);
}
