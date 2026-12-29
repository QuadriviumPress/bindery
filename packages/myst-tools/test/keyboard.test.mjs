import test from 'node:test';
import assert from 'node:assert/strict';
import { mkdtempSync, readFileSync, writeFileSync, rmSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { install } from '../../../config/myst/shared/keyboard.mjs';
import vm from 'node:vm';

test('only MyST pages get one listener, respecting controls and browser shortcuts', t => {
  const root = mkdtempSync(join(tmpdir(), 'keyboard-'));
  t.after(() => rmSync(root, {recursive:true, force:true}));
  mkdirSync(join(root, 'book'));
  const page = join(root, 'book/index.html');
  writeFileSync(page, '<meta name="generator" content="mystmd"><body></body>');
  writeFileSync(join(root, 'simulation.html'), '<body></body>');
  install(root);
  install(root);
  assert.equal(readFileSync(join(root, 'simulation.html'), 'utf8'), '<body></body>');
  const html = readFileSync(page, 'utf8');
  assert.equal(html.split('myst-keyboard').length, 2);
  const clicks = [];
  let listener;
  const document = {
    body: {}, getSelection: () => ({isCollapsed:true}),
    addEventListener: (_, fn) => { listener = fn; },
    querySelector: s => s.startsWith('dialog') ? null : {href:'/book/page', click: () => clicks.push(s)}
  };
  vm.runInNewContext(html.match(/<script[^>]*>(.*?)<\/script>/s)[1], {document});
  for (const props of [{}, {key:'ArrowLeft'}, {target:{}}, {shiftKey:true}, {defaultPrevented:true},
                       {key:'Enter'}, {ctrlKey:true}, {isComposing:true}, {repeat:true}]) {
    listener({target:document.body, key:'ArrowRight', preventDefault(){}, ...props});
  }
  assert.equal(clicks.length, 2);
  assert.match(clicks[0], /next/);
  assert.match(clicks[1], /prev/);
});
