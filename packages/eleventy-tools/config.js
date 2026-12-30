import { book } from './book.js';

/** Add the prefix to root-relative href/src values. Leaves //, ./, ../, # and absolute URLs alone. */
export function prefixUrls(html, pathPrefix) {
  const prefix = pathPrefix.replace(/\/+$/, '');
  if (!prefix) return html;
  return html.replace(
    /(\s(?:href|src)=)"(\/(?!\/)[^"]*)"/g,
    (_, attribute, url) => `${attribute}"${prefix}${url}"`
  );
}

/**
 * Apply the settings every book shares and return the Eleventy configuration.
 * `watch` lists source paths outside the template graph, `passthrough` maps
 * source paths to output paths, and other keys override the returned object.
 */
export function configureBook(config, { watch = [], passthrough = {}, ...overrides } = {}) {
  // The input is the repo root, so .eleventyignore lists exclusions explicitly.
  config.setUseGitIgnore(false);
  for (const target of watch) config.addWatchTarget(target);

  // Eleventy's HtmlBasePlugin also rewrites relative URLs, which the viewer
  // compares literally. Script bodies use the `url` filter instead.
  config.addTransform('pathPrefix', function (content) {
    const output = this.page?.outputPath;
    return typeof output === 'string' && output.endsWith('.html')
      ? prefixUrls(content, book.pathPrefix)
      : content;
  });
  // window.Book.rootUrl and baseHref are concatenated with /paths.
  config.addFilter('trimSlash', value => String(value).replace(/\/+$/, ''));

  // `book` already names the parsed content in most books.
  config.addGlobalData('catalog', book);

  config.addPassthroughCopy({ assets: 'assets', ...passthrough });
  // Serve large media from the source folder rather than copying on each rebuild.
  config.setServerPassthroughCopyBehavior('passthrough');

  return {
    dir: { input: '.', includes: '_includes', layouts: '_includes/layouts', data: '_data' },
    templateFormats: ['njk'],
    htmlTemplateEngine: 'njk',
    pathPrefix: book.pathPrefix,
    ...overrides,
  };
}
