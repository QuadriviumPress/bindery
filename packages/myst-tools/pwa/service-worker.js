const base = new URL(self.registration.scope);
const VERSION = 'v3';
// CacheStorage is shared by every application on this origin, including books
// installed under other paths. Never read or remove another scope's caches.
const bookSlug = decodeURIComponent(base.pathname.replace(/\/+$/, '').split('/').filter(Boolean).pop() || 'book');
const CACHE_PREFIX = `${bookSlug}:${encodeURIComponent(base.href)}:`;
// Earlier releases used a fixed kebab-case slug for some installations.
const oldSlug = bookSlug.replace(/[A-Z]/g, letter => '-' + letter.toLowerCase());
const oldPrefix = `${oldSlug}:${encodeURIComponent(base.href)}:`;
const STATIC_CACHE = `${CACHE_PREFIX}static-${VERSION}`;
const PAGE_CACHE = `${CACHE_PREFIX}pages-${VERSION}`;
const scoped = (path = '') => new URL(path, base).toString();

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(STATIC_CACHE)
      .then((cache) => cache.addAll([scoped(''), scoped('offline.html'), scoped('manifest.webmanifest')]))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys
        .filter((key) => (key.startsWith(CACHE_PREFIX) || key.startsWith(oldPrefix)) && ![STATIC_CACHE, PAGE_CACHE].includes(key))
        .map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener('fetch', (event) => {
  const { request } = event;
  const target = new URL(request.url);
  if (request.method !== 'GET' || target.origin !== base.origin || !target.pathname.startsWith(base.pathname)) return;

  // Bulk requests go directly into the staging cache. Never report a stale
  // edition index as a successful online update check.
  if ((request.cache === 'reload' && request.credentials === 'omit') ||
      target.pathname === base.pathname + 'offline-edition.json') return;

  // Chapter JSON, configuration, and CSS use stable URLs. Revalidate online so
  // a deployment reaches returning readers; retain successful responses offline.
  event.respondWith((async () => {
    try {
      const response = await fetch(request, { cache: 'no-cache' });
      if (response.status === 200) {
        const copy = response.clone();
        event.waitUntil(caches.open(PAGE_CACHE)
          .then((cache) => cache.put(request, copy))
          .catch(() => {})); // Storage limits must not prevent online reading.
      }
      return response;
    } catch {
      const prefix = 'offline-book:' + base.href + ':';
      const state = await caches.open(prefix + 'state');
      const saved = await state.match(scoped('offline-edition.json'));
      if (saved) {
        const cache = await caches.open(prefix + (await saved.json()).version);
        target.search = '';
        target.hash = '';
        target.pathname = target.pathname.split("/").map(part => encodeURIComponent(decodeURIComponent(part))).join("/");
        let hit = await cache.match(target.href);
        if (!hit && request.mode === 'navigate') {
          target.pathname = target.pathname.replace(/\/?$/, '/index.html');
          hit = await cache.match(target.href);
        }
        if (hit) return hit;
      }
      const pages = await caches.open(PAGE_CACHE);
      const staticAssets = await caches.open(STATIC_CACHE);
      const cached = (await pages.match(request)) || (await staticAssets.match(request));
      if (cached) return cached;
      if (request.mode === 'navigate') return staticAssets.match(scoped('offline.html'));
      return Response.error();
    }
  })());
});
