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
  fs.cpSync(join(source, 'pwa'), join(cwd, 'pwa'), { recursive: true });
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
});
