import { indexEdition } from "./offline-edition.mjs";
import { install as installKeyboard } from './keyboard.mjs';
import { readerOptimizer } from './reader-performance.mjs';
import fs from 'node:fs';
import path from 'node:path';
import process from 'node:process';
import sharp from 'sharp';
import YAML from 'yaml';

export async function setupPwa({ themeColor, h5p }) {
  const root = process.cwd();
  const output = path.join(root, '_build', 'html');
  const config = YAML.parse(fs.readFileSync(path.join(root, 'myst.yml'), 'utf8'));
  const rawBase = process.env.BASE_URL || '/';
  const basePath = rawBase === '/' ? '/' : `/${rawBase.replace(/^\/+|\/+$/g, '')}/`;
  const url = (name = '') => `${basePath}${name}`.replace(/\/+/g, '/');

  if (!fs.existsSync(output)) throw new Error('Missing _build/html; run MyST before PWA setup.');

  // MyST also copies static files below /build. H5P uses the stable root copy;
  // remove the unreachable duplicate to avoid nearly doubling deployments.
  const duplicateH5p = path.join(output, 'build', 'h5p');
  if (h5p && fs.existsSync(duplicateH5p)) fs.rmSync(duplicateH5p, { recursive: true });

  const title = config.project?.title || config.site?.title || 'MyST Book';
  const shortName = config.project?.short_title || title;
  const description = config.project?.description || `Read ${title} online or offline.`;
  const manifest = {
    name: title,
    short_name: shortName,
    description,
    start_url: basePath,
    scope: basePath,
    display: 'standalone',
    background_color: '#ffffff',
    theme_color: themeColor,
    categories: ['books', 'education'],
    icons: [192, 512].flatMap((size) => [
      { src: url(`icons/icon-${size}.png`), sizes: `${size}x${size}`, type: 'image/png', purpose: 'any' },
      { src: url(`icons/icon-${size}-maskable.png`), sizes: `${size}x${size}`, type: 'image/png', purpose: 'maskable' }
    ])
  };

  fs.mkdirSync(path.join(output, 'icons'), { recursive: true });
  fs.writeFileSync(path.join(output, 'manifest.webmanifest'), `${JSON.stringify(manifest, null, 2)}\n`);
  fs.copyFileSync(new URL("./pwa/download.js", import.meta.url), path.join(output, "offline-download.js"));
  const worker = new URL('./pwa/service-worker.js', import.meta.url);
  fs.copyFileSync(worker, path.join(output, 'service-worker.js'));
  if (!/^#[0-9a-f]{6}$/i.test(themeColor)) throw new Error('Invalid theme color');
  const offline = fs.readFileSync(new URL('./pwa/offline.html', import.meta.url), 'utf8');
  fs.writeFileSync(path.join(output, 'offline.html'), offline.replaceAll('#315c8c', themeColor));

  const logoCandidates = [
    path.join(root, 'images', 'logo.svg'),
    path.join(root, 'images', 'logo.png'),
  ];
  const logo = logoCandidates.find((candidate) => fs.existsSync(candidate));
  if (!logo) throw new Error('Missing logo for PWA icons (tried images/logo.svg, images/logo.png).');

  for (const size of [192, 512]) {
    await sharp(logo).resize(size, size).png().toFile(path.join(output, 'icons', `icon-${size}.png`));
    await sharp(logo).resize(size, size, { fit: 'contain', background: themeColor }).png().toFile(path.join(output, 'icons', `icon-${size}-maskable.png`));
  }

  const htmlFiles = [];
  function collect(dir) {
    for (const entry of fs.readdirSync(dir, { withFileTypes: true })) {
      const target = path.join(dir, entry.name);
      if (entry.isDirectory()) collect(target);
      else if (entry.name.endsWith('.html')) htmlFiles.push(target);
    }
  }
  collect(output);

  const tags = `<link rel="manifest" href="${url('manifest.webmanifest')}">\n<meta name="theme-color" content="${themeColor}">\n<link rel="apple-touch-icon" href="${url('icons/icon-192.png')}">`;
  const registration = `<script>if ('serviceWorker' in navigator) window.addEventListener('load', () => navigator.serviceWorker.register('${url('service-worker.js')}', { scope: '${basePath}' }).catch(console.error));</script>`;
  // Include the listener on landing pages too, for client-side chapter navigation.
  const simulations = config.project?.plugins?.some(plugin => /(^|\/)simulation\.mjs$/.test(plugin.path ?? plugin));
  const themeScript = '<script id="openlyceum-theme">';
  const theme = simulations
    ? fs.readFileSync(new URL('./openlyceum-theme.js', import.meta.url), 'utf8')
    : '';
  const accessibility = fs.readFileSync(new URL('./reader-accessibility.js', import.meta.url), 'utf8');
  const readerScript = '<script id="qp-reader-accessibility">' + accessibility + '</script>';
  const optimize = readerOptimizer(output, config, basePath);
  for (const file of htmlFiles) {
    let html = fs.readFileSync(file, 'utf8');
    if (html.includes('name="generator" content="mystmd"')) {
      html = await optimize(html, file);
      if (!html.includes('id="qp-download"')) html = html.replace("</body>", `<script defer id="qp-download" src="${url("offline-download.js")}"></script></body>`);
      html = html.includes('<script id="qp-reader-accessibility">')
        ? html.replace(/<script id="qp-reader-accessibility">[\s\S]*?<\/script>/, () => readerScript)
        : html.replace('</body>', () => readerScript + '\n</body>');
    }
    if (theme && html.includes('name="generator" content="mystmd"')) {
      const script = themeScript + theme + '</script>';
      html = html.includes(themeScript)
        ? html.replace(/<script id="openlyceum-theme">[\s\S]*?<\/script>/, () => script)
        : html.replace('</body>', () => script + '\n</body>');
    }
    if (h5p) html = html.replace(
      /<iframe\b(?![^>]*\bloading=)(?=[^>]*\bsrc=(['"])[^'"]*\/h5p\/embed\.html(?:\?[^'"]*)?\1)/gi,
      '<iframe loading="lazy"'
    );
    if (!html.includes('manifest.webmanifest')) html = html.replace('</head>', `${tags}\n</head>`);
    if (!html.includes('serviceWorker.register')) html = html.replace('</body>', `${registration}\n</body>`);
    fs.writeFileSync(file, installKeyboard(html));
  }

  indexEdition(output, { staticBook: optimize.staticBook });
  console.log(`PWA assets installed in _build/html for scope ${basePath}`);
}
