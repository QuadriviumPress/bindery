import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import test from 'node:test';
import vm from 'node:vm';

test('offline install, cache rotation and fallback stay inside the registration scope', async () => {
  const scope = 'https://example.org/myBook/';
  const events = {};
  const old = 'my-book:' + encodeURIComponent(scope) + ':pages-v2';
  const other = 'myBook:' + encodeURIComponent(scope + 'other/') + ':pages-v2';
  const stores = new Map([[old, {}], [other, {}]]);
  const caches = {
    async keys() { return [...stores.keys()]; },
    async delete(key) { stores.delete(key); },
    async open(key) {
      if (!stores.has(key)) stores.set(key, {
        async addAll(items) { this.items = items; },
        async match(url) { return this.items?.includes(url) ? url : undefined; }
      });
      return stores.get(key);
    }
  };
  const self = {registration:{scope}, addEventListener:(key, fn) => { events[key] = fn; },
                skipWaiting(){}, clients:{claim(){}}};
  vm.runInNewContext(readFileSync(new URL('../pwa/service-worker.js', import.meta.url), 'utf8'),
                     {self, caches, URL, fetch:async () => { throw Error('offline'); }});
  let result;
  const capture = promise => { result = promise; };
  for (const name of ['install', 'activate']) {
    events[name]({waitUntil:capture});
    await result;
  }
  assert.ok(stores.has(other));
  assert.ok(!stores.has(old));
  events.fetch({request:{method:'GET', url:scope+'missing', mode:'navigate'}, respondWith:capture});
  assert.equal(await result, scope+'offline.html');
  const prefix = 'offline-book:' + scope + ':';
  stores.set(prefix + 'state', { match: async () => ({ json: () => ({version:'saved'}) }) });
  stores.set(prefix + 'saved', {
    match: async url => [scope+'chapter/index.html', scope+'build/%24.js'].includes(url) ? url : undefined
  });
  for (const [path, file] of [['chapter?x=1', 'chapter/index.html'], ['chapter/', 'chapter/index.html'], ['build/$.js', 'build/%24.js']]) {
    events.fetch({request:{method:'GET', url:scope+path, mode:'navigate'}, respondWith:capture});
    assert.equal(await result, scope+file);
  }
  events.fetch({request:{method:'GET', url:scope+'offline-edition.json'}, respondWith:assert.fail});
  events.fetch({request:{method:'GET', url:'https://example.org/elsewhere'}, respondWith:assert.fail});
});
