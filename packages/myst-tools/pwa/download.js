// A separate cache per edition keeps an interrupted update from replacing a book.
const editionBase = new URL('.', document.currentScript.src);
// Let the MyST theme hydrate before changing the server-rendered sidebar.
window.addEventListener('load', () => setTimeout(() => {
  if (!navigator.serviceWorker || !navigator.locks || !window.caches || window.top !== window) return;
  const base = editionBase;
  const prefix = 'offline-book:' + base.href + ':';
  const marker = new URL('offline-edition.json', base).href;
  const mb = bytes => (bytes / 1e6).toFixed(1) + ' MB';
  const button = document.createElement('button');
  button.textContent = 'Offline reading';
  button.style.cssText = 'display:block;margin:0 auto .6rem;text-decoration:underline;font-size:.9rem';
  const dialog = document.createElement('dialog');
  dialog.setAttribute('aria-labelledby', 'qp-offline-title');
  dialog.style.cssText = 'margin:auto;padding:1.5rem;max-width:min(26rem,92vw);border-radius:1rem;color:CanvasText;background:Canvas;box-shadow:0 8px 40px #0004';
  dialog.innerHTML = `<h2 id="qp-offline-title" style="font-weight:bold;font-size:1.2rem">Offline reading</h2>
    <p style="margin:1rem 0">Save all chapters and local web media on this device. External resources and separate print downloads require a connection. Keep this tab open until saving finishes.</p>
    <p role="status"></p><div style="display:flex;flex-wrap:wrap;gap:1rem;margin-top:1rem">
    <button hidden>Download book</button><button hidden>Remove download</button><button>Close</button></div>`;
  const status = dialog.querySelector('[role=status]');
  const [save, remove, close] = dialog.querySelectorAll('button');
  for (const control of [save, remove, close]) control.style.textDecoration = 'underline';
  close.onclick = () => dialog.close();
  function attach() {
    if (!dialog.isConnected && document.body) document.body.append(dialog);
    if (button.isConnected) return;
    const footer = document.querySelector('.myst-primary-sidebar-footer');
    if (footer) footer.prepend(button);
  }
  new MutationObserver(attach).observe(document, { childList: true, subtree: true });
  attach();

  async function latest() {
    const response = await fetch(marker, { cache: 'no-store' });
    if (!response.ok) throw Error();
    return response.json();
  }
  let edition;
  let busy = false;
  async function inspect() {
    save.hidden = remove.hidden = true;
    status.textContent = 'Checking download…';
    const stored = await caches.match(marker, { cacheName: prefix + 'state' });
    const current = stored && await stored.json();
    remove.hidden = !current;
    try {
      const registration = await navigator.serviceWorker.getRegistration(base.href);
      if (registration?.scope !== base.href || !registration.active) throw Error();
      edition = await latest();
      if (current?.version === edition.version) {
        status.textContent = 'Saved and up to date · ' + mb(current.bytes);
        return;
      }
      const estimate = await navigator.storage?.estimate().catch(() => null);
      const free = estimate?.quota - estimate?.usage;
      status.textContent = (current ? 'Update available · ' : 'Book size · ') + mb(edition.bytes)
        + (Number.isFinite(free) ? ' · About ' + mb(free) + ' available' : '');
      save.textContent = current ? 'Update download' : 'Download book';
      save.hidden = false;
    } catch {
      status.textContent = current ? 'Saved · ' + mb(current.bytes) + '. Unable to check for updates.' : 'Connect and reopen to check availability.';
    }
  }
  async function change(download) {
    const state = await caches.open(prefix + 'state');
    const previous = await (await state.match(marker))?.json();
    const keep = previous && prefix + previous.version;
    for (const key of await caches.keys()) {
      if (key.startsWith(prefix) && key !== prefix + 'state' && key !== keep) await caches.delete(key);
    }
    if (!download) {
      await state.delete(marker);
      if (keep) await caches.delete(keep);
      return;
    }
    const { version, files, bytes } = edition;
    if (previous?.version === version) return;
    const name = prefix + version;
    const cache = await caches.open(name);
    try {
      for (let i = 0; i < files.length; i += 6) {
        status.textContent = 'Saving ' + Math.floor(100 * i / files.length) + '%';
        const batch = files.slice(i, i + 6).map(file => {
          const url = new URL(file, base);
          if (!url.href.startsWith(base.href)) throw Error();
          return new Request(url, { cache: 'reload', credentials: 'omit' });
        });
        await cache.addAll(batch);
      }
      if ((await latest()).version !== version) throw Error();
      await state.put(marker, Response.json({ version, bytes }));
    } catch (error) {
      await caches.delete(name);
      throw error;
    }
    if (keep) await caches.delete(keep);
  }
  async function run(action) {
    if (busy) return;
    busy = true;
    save.hidden = remove.hidden = true;
    try {
      if (action) await navigator.locks.request(prefix, () => change(action === 'save'));
      await inspect();
    } catch {
      status.textContent = 'Could not finish. Check your connection and storage, then reopen to retry.';
    } finally {
      busy = false;
    }
  }
  button.onclick = () => { dialog.showModal(); run(); };
  save.onclick = () => run('save');
  remove.onclick = () => run('remove');
}, 500));
