// Exercise install and activation against local output without registering a
// service worker in a persistent browser profile.
import { readFileSync, statSync } from 'node:fs';
import { resolve } from 'node:path';
import { runInNewContext } from 'node:vm';
import assert from 'node:assert/strict';

for (const book of process.argv.slice(2)) {
  const root = resolve(book, '_site');
  const prefix = '/' + book.split('/').at(-1) + '/';
  const scope = 'https://reader.test' + prefix;
  const other = 'qp:https://reader.test/other/:precache-1';
  const stale = 'qp:' + scope + ':precache-old';
  const keys = new Set([other, stale, 'unrelated', 'physics-book-other']);
  const handlers = {};
  const urls = [];
  const worker = {
    registration: { scope },
    clients: { claim() {} },
    skipWaiting() {},
    addEventListener(name, fn) {
      handlers[name] = fn;
    },
  };
  const caches = {
    async open(key) {
      keys.add(key);
      return {
        async addAll(list) {
          urls.push(...list);
        },
        async add(url) {
          urls.push(url);
        },
      };
    },
    async keys() {
      return [...keys];
    },
    async delete(key) {
      return keys.delete(key);
    },
  };
  runInNewContext(readFileSync(root + '/sw.js', 'utf8'), { self: worker, caches, URL });
  for (const name of ['install', 'activate']) {
    let pending;
    handlers[name]({
      waitUntil(task) {
        pending = task;
      },
    });
    await pending;
  }
  assert(
    keys.has(other) && keys.has('physics-book-other') && keys.has('unrelated') && !keys.has(stale),
    book
  );
  assert(urls.includes(prefix + 'assets/js/book-viewer.js'));
  for (const url of urls) {
    assert(url.startsWith(prefix), url);
    const file = url.slice(prefix.length) + (url.endsWith('/') ? 'index.html' : '');
    assert(statSync(resolve(root, file)).isFile(), url);
  }
  console.log(book, urls.length, 'offline resources verified');
}
