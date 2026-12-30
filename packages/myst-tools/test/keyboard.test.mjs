import test from 'node:test';
import assert from 'node:assert/strict';
import { install } from '../keyboard.mjs';
import vm from 'node:vm';

test('only MyST pages get one listener, respecting controls and browser shortcuts', () => {
  const simulation = '<body></body>';
  assert.equal(install(simulation), simulation);
  const html = install(install('<meta name="generator" content="mystmd"><body></body>'));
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
