import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import sharp from 'sharp';

const katexRoot = fileURLToPath(new URL('./katex/', import.meta.url));
const katexCdn = 'https://cdn.jsdelivr.net/npm/katex@0.15.2/dist/katex.min.css';
const katexClient = 'href:`' + katexCdn + '`,integrity:`sha384-MlJdn/WNKDGXveldHDdyRP1R4CTHr3FeuDNfhsLPYrq2t0UBkUdK2jyTnXPEK1NQ`,crossOrigin:`anonymous`';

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

function localKatexCss() {
  return fs.readFileSync(path.join(katexRoot, 'katex.min.css'), 'utf8')
    .replace(/,url\(fonts\/[^)]+\.woff\) format\("woff"\),url\(fonts\/[^)]+\.ttf\) format\("truetype"\)/g, '')
    .replaceAll('@font-face{', '@font-face{font-display:swap;');
}

const printImages = '<script id="qp-print-images">addEventListener("beforeprint",()=>{for(const image of document.images)image.loading="eager"})</script>';

function imageSrc(tag) {
  return tag.match(/\ssrc="([^"]+)"/)?.[1];
}

function chromeImage(tag, src = imageSrc(tag)) {
  return /\bclass="[^"]*\bh-9\b/.test(tag) || /\/logo(?:-dark)?-[^/"']+\./i.test(src || '');
}

// Long chapters inline a multi-megabyte React Router flight payload after the
// article HTML. Moving it beside the page lets the document and
// render-blocking CSS finish sooner. It is stored as text and fetched, because
// compiling it as a script blocks the main thread. The inline close() that
// follows is held back until the payload has been enqueued. A deployment can
// publish the page moments before its payload, so retry for about 30 seconds.
// Never pass a failure to the stream: React would replace the readable static
// page with a blank one.
const streamScript = /<script>window\.__reactRouterContext\.streamController\.enqueue\(([\s\S]*?)\);?\s*<\/script>/g;
const streamFile = 'qp-react-stream.txt';
const streamMinBytes = 50000;

function extractReactStream(html, file, output, basePath) {
  if (!file) return html;
  const scripts = [...html.matchAll(streamScript)];
  if (scripts.reduce((sum, [tag]) => sum + tag.length, 0) < streamMinBytes) return html;
  let source;
  try {
    const chunks = scripts.map(match => JSON.parse(match[1]));
    if (!chunks.every(chunk => typeof chunk === 'string')) return html;
    source = chunks.join('');
  } catch {
    return html; // Keep the working inline payload if its format changes.
  }
  const target = path.join(path.dirname(file), streamFile);
  fs.writeFileSync(target, source);
  // Resolve from the site root, because a page URL may lack its trailing slash.
  // The content hash keeps new HTML from hydrating with a cached older stream.
  const url = basePath + encodeURI(path.relative(output, target).split(path.sep).join('/')) +
    '?v=' + createHash('sha256').update(source).digest('hex').slice(0, 12);
  const loader = '<script id="qp-react-stream">{const context=window.__reactRouterContext,stream=context.streamController;' +
    'context.streamController={enqueue(){},close(){}};' +
    `const load=tries=>fetch(${JSON.stringify(url)},tries?{cache:"reload"}:{}).then(response=>{if(!response.ok)throw Error("Chapter data "+response.status);return response.text()})` +
    '.catch(error=>{if(tries>5)throw error;return new Promise(done=>setTimeout(done,500*2**tries)).then(()=>load(tries+1))});' +
    'load(0).then(text=>{stream.enqueue(text);stream.close()}).catch(error=>console.warn(error))}</script>';
  let first = true;
  return html.replace(streamScript, () => {
    if (!first) return '';
    first = false;
    return loader;
  });
}

function installKatex(output, basePath) {
  if (!fs.existsSync(path.join(katexRoot, 'katex.min.css'))) return false;
  const dest = path.join(output, 'katex');
  fs.mkdirSync(path.join(dest, 'fonts'), { recursive: true });
  fs.writeFileSync(path.join(dest, 'katex.min.css'), localKatexCss());
  for (const name of fs.readdirSync(path.join(katexRoot, 'fonts'))) {
    fs.copyFileSync(path.join(katexRoot, 'fonts', name), path.join(dest, 'fonts', name));
  }
  const assets = path.join(output, '_assets');
  if (!fs.existsSync(assets)) return true;
  const local = 'href:`' + basePath + 'katex/katex.min.css`';
  for (const name of fs.readdirSync(assets)) {
    if (!name.endsWith('.js')) continue;
    const file = path.join(assets, name);
    const source = fs.readFileSync(file, 'utf8');
    if (!source.includes(katexCdn) && !source.includes(basePath + 'katex/katex.min.css')) continue;
    const result = source.replaceAll(katexClient, local).replaceAll('href:`' + katexCdn + '`', local);
    if (result !== source) fs.writeFileSync(file, result);
  }
  return true;
}

export function readerOptimizer(output, config, basePath = '/') {
  const hostedKatex = installKatex(output, basePath);
  const staticBook = optimizeTheme(output, config);
  const katexHref = basePath + 'katex/katex.min.css';
  const katexPreload = hostedKatex
    ? `<link rel="preload" href="${basePath}katex/fonts/KaTeX_Main-Regular.woff2" as="font" type="font/woff2" crossorigin>`
    : '';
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
  const optimize = async (html, file) => {
    // Refresh a previous reader pass when rebuilding an existing output tree.
    html = html.includes('<style id="qp-reader-performance">')
      ? html.replace(/<style id="qp-reader-performance">[\s\S]*?<\/style>/, () => style)
      : html.replace('</head>', style + '</head>');
    html = html.replace(/<link rel="preload" href="[^"]*katex\/fonts\/KaTeX_Main-Regular\.woff2"[^>]*>/g, '');
    if (hostedKatex) {
      html = html.replace(/<link rel="stylesheet" href="(?:https:\/\/cdn\.jsdelivr\.net\/npm\/katex@0\.15\.2\/dist\/katex\.min\.css|[^"]*\/katex\/katex\.min\.css)"[^>]*>/g,
        `<link rel="stylesheet" href="${katexHref}"/>`);
      // Serialized page state escapes its quotes, so this matches rendered math only.
      if (/<span class="katex[ "-]/.test(html)) html = html.replace(/<style id="qp-reader-performance">[\s\S]*?<\/style>/, block => block + katexPreload);
    }
    const marker = '<meta id="qp-static-reader" name="qp-static-reader" content="true">';
    // Only notebook widgets use these CDN styles. React matches the links while
    // hydrating, so keep them and stop the download with `disabled`. Releases
    // before 2.12 loaded them late instead, so undo either form first.
    const unused = '<link disabled="" ';
    html = html.replace(marker, '').replaceAll(unused, '<link ')
      .replaceAll('<link media="print" onload="this.media=\'all\'" ', '<link ');
    if (staticBook) {
      html = html.replace('</head>', marker + '</head>');
      html = html.replace(/<link rel="stylesheet" href="https:\/\/(?:cdn\.jsdelivr\.net\/npm\/jupyter-matplotlib@[^"]+\/mpl_widget|cdnjs\.cloudflare\.com\/ajax\/libs\/font-awesome\/[^"]+\/font-awesome)\.css"\s*\/>/g, tag => tag.replace('<link ', unused));
    }
    // The theme preloads every chapter figure even when LCP is text. Keep the
    // logos and the first content image, and lazy-load later figures so they
    // do not compete with CSS, fonts and the document on first paint.
    const markup = /<script\b[^>]*>[\s\S]*?<\/script>|<img\b[^>]*>/gi;
    let firstContentSrc;
    for (const {0:tag} of html.matchAll(markup)) {
      if (tag.startsWith('<script')) continue;
      const src = imageSrc(tag);
      if (src && !chromeImage(tag, src)) {
        firstContentSrc = src;
        break;
      }
    }
    html = html.replace(/<link rel="preload" as="image" href="([^"]+)"\s*\/?>/g, (tag, href) =>
      chromeImage('', href) || href === firstContentSrc ? tag : '');
    // Pages are readable before hydration. Let CSS, fonts and the first figure
    // download ahead of the theme's JavaScript.
    html = html.replace(/<link rel="modulepreload" (?![^>]*\bfetchpriority=)/g, '<link rel="modulepreload" fetchpriority="low" ');
    html = html.includes('<script id="qp-print-images">')
      ? html.replace(/<script id="qp-print-images">[\s\S]*?<\/script>/, () => printImages)
      : html.replace('</body>', printImages + '</body>');
    // Exclude serialized state and scripts containing markup examples.
    const tags = /<script\b[^>]*>[\s\S]*?<\/script>|<iframe\b[^>]*>|<img\b[^>]*>/gi;
    let result = '', offset = 0, keptEager = false;
    for (const {0:tag, index} of html.matchAll(tags)) {
      if (tag.startsWith('<script')) continue;
      let replacement = tag;
      if (tag.startsWith('<iframe')) {
        if (!/\sloading\s*=/i.test(tag)) replacement = tag.replace('<iframe', '<iframe loading="lazy"');
      } else {
        if (!/\swidth=/.test(tag) && (!/\sheight=/.test(tag) || tag.includes('height="2.25rem"'))) {
          const src = imageSrc(tag);
          const size = src && await dimensions(src);
          if (size?.width && size.height) {
            replacement = tag.replace(' height="2.25rem"', '').replace('<img', `<img data-qp-size width="${size.width}" height="${size.height}"`);
          }
        }
        const src = imageSrc(replacement);
        if (src && !chromeImage(replacement, src) && !keptEager) keptEager = true;
        else if (src && !chromeImage(replacement, src) && !/\sloading\s*=/i.test(replacement)) {
          replacement = replacement.replace('<img', '<img loading="lazy"');
        }
      }
      result += html.slice(offset, index) + replacement;
      offset = index + tag.length;
    }
    return extractReactStream(result + html.slice(offset), file, output, basePath);
  };
  return Object.assign(optimize, { staticBook });
}
