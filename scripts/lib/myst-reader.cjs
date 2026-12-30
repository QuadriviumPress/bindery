// Serve only the selected build on an ephemeral loopback origin for Chromium.
// Service workers require a real secure context and don't see Playwright routes.
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const types = { html: 'text/html', js: 'text/javascript', mjs: 'text/javascript',
  css: 'text/css', json: 'application/json', svg: 'image/svg+xml', txt: 'text/plain', webmanifest: 'application/manifest+json',
  png: 'image/png', jpg: 'image/jpeg', webp: 'image/webp', woff2: 'font/woff2', wasm: 'application/wasm' };

async function serve(dir, prefix, { gzip = false } = {}) {
  const root = fs.realpathSync(dir);
  let revision = 0;
  const server = http.createServer((req, res) => {
    try {
      const url = decodeURIComponent(new URL(req.url, 'http://localhost').pathname);
      if (!url.startsWith(prefix)) throw Error();
      let file = fs.realpathSync(path.join(root, url.slice(prefix.length)));
      if (fs.statSync(file).isDirectory()) file = fs.realpathSync(path.join(file, 'index.html'));
      if (!file.startsWith(root + path.sep) || !fs.statSync(file).isFile()) throw Error();
      res.setHeader('Content-Type', types[path.extname(file).slice(1)] || 'application/octet-stream');
      res.setHeader('Cache-Control', 'no-cache');
      if (url === prefix + 'service-worker.js' && revision) {
        return res.end(fs.readFileSync(file, 'utf8') + '\n// test revision ' + revision);
      }
      const stream = fs.createReadStream(file).on('error', () => res.destroy());
      if (gzip && /\bgzip\b/.test(req.headers['accept-encoding']) && /\.(html|css|js|json|svg|txt)$/.test(file)) {
        res.setHeader('Content-Encoding', 'gzip');
        stream.pipe(require('node:zlib').createGzip()).on('error', () => res.destroy()).pipe(res);
      } else stream.pipe(res);
    } catch {
      res.writeHead(404).end();
    }
  });
  await new Promise((resolve, reject) => server.once('error', reject).listen(0, '127.0.0.1', resolve));
  return { url: 'http://127.0.0.1:' + server.address().port + prefix,
    update: () => revision++, close: () => { server.close(); server.closeAllConnections(); } };
}
module.exports = { serve };
