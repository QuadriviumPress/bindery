#!/usr/bin/env node
// Run from a book root. The build scripts in each book call these commands.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const [command, ...args] = process.argv.slice(2);
const commands = {
  verify: () => import('./verify-myst.mjs'),
  structure() {
    const script = fileURLToPath(new URL('./verify_book.py', import.meta.url));
    const { status, error } = spawnSync('python3', [script, ...args], { stdio: 'inherit' });
    if (error) throw error;
    process.exitCode = status ?? 1;
  },
  'check-site': () => import('./check-site.mjs'),
  async pwa() {
    const { setupPwa } = await import('./setup-pwa.mjs');
    const { themeColor = '#315c8c' } = JSON.parse(readFileSync('scripts/site-check.json', 'utf8'));
    await setupPwa({ themeColor, h5p: existsSync('h5p/embed.html') });
  },
  async photos() {
    const { convertPhotos } = await import('./web-photos.mjs');
    await convertPhotos(args);
  }
};

if (!Object.hasOwn(commands, command ?? '')) {
  console.error('Usage: myst-tools verify | structure | pwa | check-site | photos photo.jpg [...]');
  process.exit(2);
}
await commands[command]();
