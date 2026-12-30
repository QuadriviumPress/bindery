import fs from 'node:fs';
import path from 'node:path';
import sharp from 'sharp';

// Keep the existing MyST disclosure, scroll container and keyboard controls.
// Reserve the same space while its initial empty nav is being hydrated.
const style = `<style id="qp-reader-performance">
:where(img[data-qp-size]) { width: auto; }
@media screen and (max-width: 1023px) {
  article:has(h2 ~ h2, h3 ~ h3, h2 ~ h3, h3 ~ h2) > div.block.my-10:has(+ #skip-to-article):not(:has(> .myst-outline-section[data-state="closed"])) {
    height: 12rem;
  }
  article > div.block.my-10:has(+ #skip-to-article) .myst-outline {
    margin-top: 0;
    max-height: 12rem !important;
  }
}
/* Limit containment to late, expensive blocks in long chapters. Keep headings,
   interactive embeds and the opening screen in normal layout. The estimates
   are replaced by remembered heights once a block has been rendered. */
@media screen {
  article.content:has(> :nth-child(100)) > :is(ol, ul):nth-child(n+20):has(> li:nth-child(3)):has(.katex):not(:has(iframe)) {
    content-visibility: auto;
    contain-intrinsic-block-size: auto 90rem;
    overflow-clip-margin: 3rem;
  }
  article.content:has(> :nth-child(100)) > div.flex.my-5.group:nth-child(n+20):has(> .overflow-x-auto .katex-display) {
    content-visibility: auto;
    contain-intrinsic-block-size: auto 4rem;
    overflow-clip-margin: 1rem;
  }
}
</style>`;

// Only rewrite known syntax in the pinned MyST book theme. The server monitor
// otherwise starts Thebe unconditionally, even for books without notebooks.
// Leave output renderers' own load calls and interactive books untouched.
const startup = 'function ServerMonitor({state:e,dispatch:t}){let{core:n,load:r,loading:c}=(0,import_dist.useThebeLoader)(),{ready:f,error:p}=(0,import_dist.useThebeServer)();return(0,import_react$10.useEffect)(()=>{n||c||r()}';
const frame = 'jsx)(`iframe`,{width:`100%`,height:`100%`,src:e.src,title:e.title,allowFullScreen:!0';
function optimizeTheme(output, config) {
  const assets = path.join(output, '_assets');
  if (!fs.existsSync(assets)) return false;
  const interactive = /"(?:thebe|jupyter|kernelspec|execute|compute|binder)"\s*:/i;
  const needsRuntime = text => interactive.test(text) ||
    /\.ipynb\b|"output_type"|"type"\s*:\s*"(?:codeCell|notebook|output)"/i.test(text);
  const staticBook = !needsRuntime(JSON.stringify(config)) &&
    !fs.readdirSync(output).some(name => name.endsWith('.json') && !name.startsWith('myst.') &&
      needsRuntime(fs.readFileSync(path.join(output, name), 'utf8')));
  for (const name of fs.readdirSync(assets)) {
    if (!/^dist-.*\.js$/.test(name)) continue;
    const file = path.join(assets, name);
    const source = fs.readFileSync(file, 'utf8');
    if (!source.includes('function ServerMonitor(')) continue;
    const guarded = startup.replace('n||c||r()', 'n||c||document.getElementById("qp-static-reader")||r()');
    let result = source.replace(frame, frame.replace('{width:', '{loading:`lazy`,width:'));
    result = result.replace(startup, guarded);
    if (result !== source) fs.writeFileSync(file, result);
    if (result.includes(guarded)) return staticBook;
    console.warn('Unknown MyST loader. Keeping the original notebook assets.');
  }
  return false;
}

export function readerOptimizer(output, config) {
  const staticBook = optimizeTheme(output, config);
  const sizes = new Map();
  async function dimensions(src) {
    const match = src.match(/\/_public\/([^/?#]+)$/);
    if (!match || !src.startsWith('/')) return;
    const name = match[1];
    if (!sizes.has(name)) {
      const file = path.join(output, '_public', name);
      sizes.set(name, sharp(file).metadata().catch(() => null));
    }
    return sizes.get(name);
  }
  return async html => {
    // Refresh a previous reader pass when rebuilding an existing output tree.
    html = html.includes('<style id="qp-reader-performance">')
      ? html.replace(/<style id="qp-reader-performance">[\s\S]*?<\/style>/, () => style)
      : html.replace('</head>', style + '</head>');
    const marker = '<meta id="qp-static-reader" name="qp-static-reader" content="true">';
    const deferred = '<link media="print" onload="this.media=\'all\'" ';
    if (!staticBook && html.includes(marker)) {
      html = html.replace(marker, '').replaceAll(deferred, '<link ');
    }
    if (staticBook && !html.includes(marker)) {
      html = html.replace('</head>', marker + '</head>');
      html = html.replace(/<link rel="stylesheet" href="https:\/\/(?:cdn\.jsdelivr\.net\/npm\/jupyter-matplotlib@[^"]+\/mpl_widget|cdnjs\.cloudflare\.com\/ajax\/libs\/font-awesome\/[^"]+\/font-awesome)\.css"\s*\/>/g, tag => tag.replace('<link ', deferred));
    }
    // Exclude serialized state and scripts containing markup examples.
    const tags = /<script\b[^>]*>[\s\S]*?<\/script>|<iframe\b[^>]*>|<img\b[^>]*>/gi;
    let result = '', offset = 0;
    for (const {0:tag, index} of html.matchAll(tags)) {
      if (tag.startsWith('<script')) continue;
      let replacement = tag;
      if (tag.startsWith('<iframe')) {
        if (!/\sloading\s*=/i.test(tag)) replacement = tag.replace('<iframe', '<iframe loading="lazy"');
      } else if (!/\swidth=/.test(tag) && (!/\sheight=/.test(tag) || tag.includes('height="2.25rem"'))) {
        const src = tag.match(/\ssrc="([^"]+)"/)?.[1];
        const size = src && await dimensions(src);
        if (size?.width && size.height) {
          replacement = tag.replace(' height="2.25rem"', '').replace('<img', `<img data-qp-size width="${size.width}" height="${size.height}"`);
        }
      }
      result += html.slice(offset, index) + replacement;
      offset = index + tag.length;
    }
    return result + html.slice(offset);
  };
}
