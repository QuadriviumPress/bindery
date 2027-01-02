import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { parse } from 'yaml';

const source = new URL('../', import.meta.url).pathname;
const run = (cwd, ...args) => spawnSync(process.execPath, [join(source, 'cli.mjs'), ...args], { cwd, encoding: 'utf8' });

function book(t, settings = {}) {
  const cwd = fs.mkdtempSync(join(tmpdir(), 'myst-cli-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  for (const dir of ['scripts', 'images', '_build/html/build/h5p']) fs.mkdirSync(join(cwd, dir), { recursive: true });
  fs.writeFileSync(join(cwd, 'scripts/site-check.json'), JSON.stringify(settings));
  fs.writeFileSync(join(cwd, 'myst.yml'), 'project: {title: Book}\n');
  fs.writeFileSync(join(cwd, 'images/logo.svg'),
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 9 9"><circle r="9"/></svg>');
  fs.writeFileSync(join(cwd, '_build/html/index.html'), '<html><head></head><body></body></html>');
  const color = () => JSON.parse(fs.readFileSync(join(cwd, '_build/html/manifest.webmanifest'), 'utf8')).theme_color;
  return { cwd, color };
}

test('pwa uses the default color and leaves other builds alone', t => {
  const { cwd, color } = book(t);
  const result = run(cwd, 'pwa');
  assert.equal(result.status, 0, result.stderr);
  assert.equal(color(), '#315c8c');
  assert.ok(fs.existsSync(join(cwd, '_build/html/build/h5p')));
});

test('pwa reads the book color and removes duplicate H5P files', t => {
  const { cwd, color } = book(t, { themeColor: '#7a3553' });
  fs.mkdirSync(join(cwd, 'h5p'));
  fs.writeFileSync(join(cwd, 'h5p/embed.html'), '');
  const result = run(cwd, 'pwa');
  assert.equal(result.status, 0, result.stderr);
  assert.equal(color(), '#7a3553');
  const offline = fs.readFileSync(join(cwd, '_build/html/offline.html'), 'utf8');
  assert.match(offline, /#7a3553/);
  assert.doesNotMatch(offline, /#315c8c/);
  assert.deepEqual(fs.readFileSync(join(cwd, '_build/html/service-worker.js')),
    fs.readFileSync(join(source, 'pwa/service-worker.js')));
  assert.ok(!fs.existsSync(join(cwd, '_build/html/build/h5p')));
});

test('pages get the simulation theme only when the book uses the plugin', t => {
  for (const [plugin, expected] of [
    ['node_modules/@quadriviumpress/myst-media/simulation.mjs', true],
    ['plugins/simulation.mjs', true],
    ['plugins/audio.mjs', false]
  ]) {
    const { cwd } = book(t);
    fs.writeFileSync(join(cwd, 'myst.yml'), `project: {title: Book, plugins: [${plugin}]}\n`);
    const page = join(cwd, '_build/html/index.html');
    fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd"/></head><body></body></html>');
    assert.equal(run(cwd, 'pwa').status, 0);
    assert.equal(fs.readFileSync(page, 'utf8').includes('openlyceum-theme'), expected, plugin);
  }
});

test('unknown and missing commands fail', t => {
  const { cwd } = book(t);
  for (const args of [[], ['build'], ['toString'], ['photos']]) {
    const result = run(cwd, ...args);
    assert.notEqual(result.status, 0);
    assert.match(result.stderr, /Usage/);
  }
});

test('the shared configuration holds only settings every book inherits', () => {
  const base = parse(fs.readFileSync(join(source, 'myst.base.yml'), 'utf8'));
  assert.deepEqual(Object.keys(base.project), ['error_rules']);
  assert.deepEqual(Object.keys(base.site), ['template', 'nav']);
});

test('accessibility support is installed once on MyST pages and leaves embeds alone', t => {
  const { cwd } = book(t);
  const page = join(cwd, '_build/html/index.html');
  const embed = join(cwd, '_build/html/animation.html');
  fs.writeFileSync(embed, '<html><head></head><body></body></html>');
  fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd"></head><body></body></html>');
  for (let i = 0; i < 2; i++) assert.equal(run(cwd, 'pwa').status, 0);
  assert.equal(fs.readFileSync(page, 'utf8').match(/id="qp-reader-accessibility"/g)?.length, 1);
  assert.ok(!fs.readFileSync(embed, 'utf8').includes('qp-reader-accessibility'));
  assert.equal(fs.readFileSync(page, 'utf8').match(/id="myst-keyboard"/g)?.length, 1);
  assert.ok(!fs.readFileSync(embed, 'utf8').includes('myst-keyboard'));
});

test('reader performance pass preserves explicit loading, author sizing and serialized HTML', t => {
  const { cwd } = book(t);
  const page = join(cwd, '_build/html/index.html');
  fs.mkdirSync(join(cwd, '_build/html/_public'));
  fs.copyFileSync(join(cwd, 'images/logo.svg'), join(cwd, '_build/html/_public/icon.svg'));
  const script = '<script>const example = \'<iframe src="example"></iframe>\';</script>';
  fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd"></head><body>' +
    '<iframe src="video"></iframe><iframe loading="eager" src="demo"></iframe>' +
    '<img src="/book/_public/icon.svg"><img width="55" src="/book/_public/icon.svg">' +
    script + '</body></html>');
  for (let i = 0; i < 2; i++) assert.equal(run(cwd, 'pwa').status, 0);
  const html = fs.readFileSync(page, 'utf8');
  assert.equal(html.match(/id="qp-reader-performance"/g)?.length, 1);
  assert.ok(html.includes(script));
  assert.ok(html.includes('<iframe loading="lazy" src="video">'));
  assert.ok(html.includes('<iframe loading="eager" src="demo">'));
  assert.ok(html.includes('width="9" height="9"'));
  assert.ok(html.includes('<img loading="lazy" width="55" src="/book/_public/icon.svg">'));
  assert.ok(!html.includes('id="qp-static-reader"'));
});

test('reader performance pass lazy-loads later figures and drops their preloads', t => {
  const { cwd } = book(t);
  const dir = join(cwd, '_build/html');
  fs.mkdirSync(join(dir, '_public'));
  fs.copyFileSync(join(cwd, 'images/logo.svg'), join(dir, '_public/logo-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.svg'));
  fs.copyFileSync(join(cwd, 'images/logo.svg'), join(dir, '_public/fig-one.svg'));
  fs.copyFileSync(join(cwd, 'images/logo.svg'), join(dir, '_public/fig-two.svg'));
  const page = join(dir, 'index.html');
  fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd">' +
    '<link rel="preload" as="image" href="/book/_public/logo-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.svg"/>' +
    '<link rel="preload" as="image" href="/book/_public/fig-one.svg"/>' +
    '<link rel="preload" as="image" href="/book/_public/fig-two.svg"/>' +
    '</head><body>' +
    '<img class="h-9 dark:hidden" src="/book/_public/logo-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.svg">' +
    '<img src="/book/_public/fig-one.svg" alt="First figure">' +
    '<img src="/book/_public/fig-two.svg" alt="Later figure" loading="eager">' +
    '<img src="/book/_public/fig-two.svg" alt="Later figure">' +
    '</body></html>');
  for (let i = 0; i < 2; i++) assert.equal(run(cwd, 'pwa').status, 0);
  const html = fs.readFileSync(page, 'utf8');
  assert.equal(html.match(/id="qp-print-images"/g)?.length, 1);
  assert.ok(html.includes('<link rel="preload" as="image" href="/book/_public/logo-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.svg"/>'));
  assert.ok(html.includes('<link rel="preload" as="image" href="/book/_public/fig-one.svg"/>'));
  assert.ok(!html.includes('href="/book/_public/fig-two.svg"'));
  assert.match(html, /<img data-qp-size width="9" height="9" class="h-9 dark:hidden" src="\/book\/_public\/logo-aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa.svg">/);
  assert.match(html, /<img data-qp-size width="9" height="9" src="\/book\/_public\/fig-one.svg" alt="First figure">/);
  assert.match(html, /<img data-qp-size width="9" height="9" src="\/book\/_public\/fig-two.svg" alt="Later figure" loading="eager">/);
  assert.match(html, /<img loading="lazy" data-qp-size width="9" height="9" src="\/book\/_public\/fig-two.svg" alt="Later figure">/);
});

test('reader performance pass lowers module preload priority once', t => {
  const { cwd } = book(t);
  const dir = join(cwd, '_build/html');
  fs.mkdirSync(dir, { recursive: true });
  const page = join(dir, 'index.html');
  fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd">' +
    '<link rel="modulepreload" href="/a.js"/><link rel="modulepreload" href="/b.js" fetchpriority="high"/></head><body></body></html>');
  for (let i = 0; i < 2; i++) assert.equal(run(cwd, 'pwa').status, 0);
  const html = fs.readFileSync(page, 'utf8');
  assert.ok(html.includes('<link rel="modulepreload" fetchpriority="low" href="/a.js"/>'));
  assert.ok(html.includes('<link rel="modulepreload" href="/b.js" fetchpriority="high"/>'));
});

test('reader performance pass externalizes a large React Router stream', t => {
  const { cwd } = book(t);
  const dir = join(cwd, '_build/html/chapter');
  fs.mkdirSync(dir, { recursive: true });
  const page = join(dir, 'index.html');
  const payload = 'x'.repeat(50000) + '\\u003c\\n';
  const stream = '<script>window.__reactRouterContext.streamController.enqueue("' + payload + '");</script>';
  fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd"></head><body>' +
    '<div hidden id="S:0">' + stream + '</div>' +
    '<script>window.__reactRouterContext.streamController.close();</script>' +
    '</body></html>');
  for (let i = 0; i < 2; i++) assert.equal(run(cwd, 'pwa').status, 0);
  const html = fs.readFileSync(page, 'utf8');
  const extracted = fs.readFileSync(join(dir, 'qp-react-stream.txt'), 'utf8');
  assert.equal(html.match(/fetch\("\/chapter\/qp-react-stream\.txt\?v=[0-9a-f]{12}",/g)?.length, 1);
  assert.ok(!html.includes('streamController.enqueue('));
  assert.ok(html.includes('streamController.close()'));
  assert.ok(!html.includes('stream.error('), 'A failed payload must leave the static page');
  assert.equal(extracted, 'x'.repeat(50000) + '<\n');
  const home = join(cwd, '_build/html/index.html');
  fs.writeFileSync(home, '<html><head><meta name="generator" content="mystmd"></head><body>' +
    '<script>window.__reactRouterContext.streamController.enqueue("short");</script>' +
    '</body></html>');
  assert.equal(run(cwd, 'pwa').status, 0);
  assert.ok(fs.readFileSync(home, 'utf8').includes('enqueue("short")'));
  assert.ok(!fs.existsSync(join(cwd, '_build/html/qp-react-stream.txt')));
});

test('reader performance pass self-hosts KaTeX and rewrites the theme loader', t => {
  const { cwd } = book(t);
  const dir = join(cwd, '_build/html');
  fs.mkdirSync(join(dir, '_assets'));
  const bundle = join(dir, '_assets/theme-katex.js');
  const page = join(dir, 'index.html');
  const cdn = 'https://cdn.jsdelivr.net/npm/katex@0.15.2/dist/katex.min.css';
  fs.writeFileSync(bundle, 'var st={rel:`stylesheet`,href:`' + cdn + '`,integrity:`sha384-MlJdn/WNKDGXveldHDdyRP1R4CTHr3FeuDNfhsLPYrq2t0UBkUdK2jyTnXPEK1NQ`,crossOrigin:`anonymous`};');
  fs.writeFileSync(page, '<html><head><meta name="generator" content="mystmd">' +
    '<link rel="stylesheet" href="' + cdn + '" integrity="sha384-MlJdn/WNKDGXveldHDdyRP1R4CTHr3FeuDNfhsLPYrq2t0UBkUdK2jyTnXPEK1NQ" crossorigin="anonymous"/>' +
    '</head><body><span class="katex">x</span></body></html>');
  const prose = join(dir, 'prose.html');
  fs.writeFileSync(prose, fs.readFileSync(page, 'utf8').replace(/<span.*<\/span>/, '<p>No math</p>'));
  for (let i = 0; i < 2; i++) assert.equal(run(cwd, 'pwa').status, 0);
  const html = fs.readFileSync(page, 'utf8');
  const script = fs.readFileSync(bundle, 'utf8');
  assert.equal(html.match(/href="\/katex\/katex\.min\.css"/g)?.length, 1);
  assert.ok(html.includes('<link rel="stylesheet" href="/katex/katex.min.css"/>'));
  assert.equal(html.match(/KaTeX_Main-Regular\.woff2/g)?.length, 1);
  const plain = fs.readFileSync(prose, 'utf8');
  assert.ok(!plain.includes('KaTeX_Main-Regular.woff2'));
  assert.ok(plain.includes('/katex/katex.min.css'));
  assert.ok(!html.includes(cdn));
  assert.ok(script.includes('href:`/katex/katex.min.css`'));
  assert.ok(!script.includes(cdn));
  assert.match(fs.readFileSync(join(dir, 'katex/katex.min.css'), 'utf8'), /font-display:swap/);
  assert.ok(fs.existsSync(join(dir, 'katex/fonts/KaTeX_Main-Regular.woff2')));
});

test('static reader optimization backs off for notebook outputs and unrecognized themes', t => {
  const { cwd } = book(t);
  const dir = join(cwd, '_build/html');
  fs.mkdirSync(join(dir, '_assets'));
  const bundle = join(dir, '_assets/dist-fixture.js');
  const page = join(dir, 'index.html');
  const html = '<html><head><meta name="generator" content="mystmd">' +
    '<link rel="stylesheet" href="https://cdn.jsdelivr.net/npm/jupyter-matplotlib@0.11.3/css/mpl_widget.css"/>' +
    '</head><body></body></html>';
  fs.writeFileSync(page, html);
  const build = () => {
    const result = run(cwd, 'pwa');
    assert.equal(result.status, 0, result.stderr);
    return fs.readFileSync(page, 'utf8');
  };
  fs.writeFileSync(join(dir, 'thebe-core.min.js'), 'runtime');
  const includesRuntime = () => JSON.parse(fs.readFileSync(join(dir, 'offline-edition.json'))).files.includes('thebe-core.min.js');
  fs.writeFileSync(bundle, 'function ServerMonitor() {}');
  assert.ok(!build().includes('qp-static-reader'));
  assert.equal(includesRuntime(), true);
  fs.writeFileSync(bundle, 'function ServerMonitor({state:e,dispatch:t}){let{core:n,load:r,loading:c}=(0,import_dist.useThebeLoader)(),{ready:f,error:p}=(0,import_dist.useThebeServer)();return(0,import_react$10.useEffect)(()=>{n||c||r()},[n,r,c])}');
  const optimized = build();
  assert.match(optimized, /id="qp-static-reader"/);
  assert.equal(includesRuntime(), false);
  assert.match(optimized, /<link disabled="" rel="stylesheet" href="[^"]*mpl_widget.css"/);
  assert.equal(build(), optimized);
  fs.writeFileSync(join(dir, 'chapter.json'), '{"type":"codeCell"}');
  const notebook = build();
  assert.doesNotMatch(notebook, /qp-static-reader|disabled/);
  assert.match(notebook, /mpl_widget.css/);
  assert.equal(includesRuntime(), true);
});
