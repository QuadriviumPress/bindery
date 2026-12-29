import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import test from 'node:test';
import { strToU8, zipSync } from 'fflate';
import sharp from 'sharp';
import { checkDocx } from '@quadriviumpress/myst-tools/check-docx';

const cli = new URL('../cli.mjs', import.meta.url).pathname;
const document = { 'word/document.xml': strToU8('<document/>') };

function fixture(t) {
  const dir = mkdtempSync(join(tmpdir(), 'word check-'));
  t.after(() => rmSync(dir, { recursive: true, force: true }));
  return (name, contents) => {
    const path = join(dir, name);
    writeFileSync(path, contents);
    return path;
  };
}

test('reject unreadable archives and empty or missing Word documents', async t => {
  const write = fixture(t);
  await assert.rejects(checkDocx(write('broken.docx', 'bad')), /Unreadable Word archive .*broken.docx/);
  for (const files of [{}, { 'word/document.xml': new Uint8Array() }]) {
    await assert.rejects(checkDocx(write('empty.docx', zipSync(files))), /Missing document in .*empty.docx/);
  }
});

test('CLI checks every document and decodes the last image through its final rows', async t => {
  const write = fixture(t);
  const run = (...args) => spawnSync(process.execPath, [cli, 'check-docx', ...args], { encoding: 'utf8' });
  const pixels = Buffer.alloc(512 * 512 * 3);
  for (let i = 0; i < pixels.length; i++) pixels[i] = (i * 31 + (i >>> 7)) & 255;
  const image = sharp(pixels, { raw: { width: 512, height: 512, channels: 3 } });
  const png = await image.png().toBuffer();
  const truncated = png.subarray(0, -100);
  assert.equal((await sharp(truncated).metadata()).width, 512);
  const files = { ...document, 'word/media/': new Uint8Array(), 'word/media/a.jpg': await image.jpeg().toBuffer() };
  const good = write('good.docx', zipSync({ ...files, 'word/media/b.png': png }));
  const bad = write('bad.docx', zipSync({ ...files, 'word/media/b.png': truncated }));
  assert.notEqual(run().status, 0);
  const valid = run(good);
  assert.equal(valid.status, 0, valid.stderr);
  const invalid = run(good, bad);
  assert.notEqual(invalid.status, 0);
  assert.match(invalid.stderr, /Unreadable image in .*bad.docx at word\/media\/b.png/);
});
