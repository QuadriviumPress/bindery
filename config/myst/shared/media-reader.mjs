// Managed by Bindery for books that embed animations and H5P activities.
import assert from 'node:assert/strict';
import { existsSync, readFileSync, readdirSync, rmSync } from 'node:fs';
import { join } from 'node:path';

export function prepare(root = '.') {
  // MyST merges static files into its persistent public directory. Retired
  // modules would otherwise remain in public.json after an incremental build.
  rmSync(join(root, '_build/site/public/animations'), { recursive: true, force: true });
}

export function check(root = '.') {
  const site = join(root, '_build/html');
  for (const file of ['offline.html', 'service-worker.js', 'h5p/embed.html']) {
    assert.ok(existsSync(join(site, file)), `Missing ${file}`);
  }
  assert.ok(!existsSync(join(site, 'build/h5p')), 'H5P was copied outside its stable URL');
  assert.match(readFileSync(join(site, 'index.html'), 'utf8'), /serviceWorker\.register/);

  const animations = new Set();
  const activities = new Set();
  for (const file of readdirSync(site, { recursive: true }).filter(name => name.endsWith('.html'))) {
    for (const [frame] of readFileSync(join(site, file), 'utf8').matchAll(/<iframe\b[^>]*>/gi)) {
      if (frame.includes('/h5p/embed.html')) {
        assert.match(frame, /loading=["']lazy["']/, `${file}: H5P embeds must load lazily`);
        const id = frame.match(/[?&](?:amp;)?id=([\w-]+)/)?.[1];
        assert.ok(id, `${file}: H5P embed has no activity id`);
        activities.add(id);
      }
      const page = frame.match(/\/animations\/([\w-]+\.html)/)?.[1];
      if (page) animations.add(page);
    }
  }

  const content = join(site, 'h5p/content');
  const published = new Set(existsSync(content) ? readdirSync(content) : []);
  for (const id of published) assert.ok(activities.has(id), `No page embeds H5P activity ${id}`);
  for (const id of activities) assert.ok(published.has(id), `Missing H5P activity ${id}`);
  for (const page of readdirSync(join(root, 'animations')).filter(name => name.endsWith('.html'))) {
    assert.ok(animations.has(page) && existsSync(join(site, 'animations', page)),
      `Animation ${page} is not published and embedded`);
  }
}

if (import.meta.main) {
  const commands = { prepare, check };
  const run = commands[process.argv[2]];
  if (!run) throw new Error('Usage: node scripts/media-reader.mjs prepare|check');
  run();
}
