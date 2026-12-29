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
  vm.runInNewContext(readFileSync(new URL('../../../config/myst/shared/service-worker.js', import.meta.url), 'utf8'),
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
  events.fetch({request:{method:'GET', url:'https://example.org/elsewhere'}, respondWith:assert.fail});
});
