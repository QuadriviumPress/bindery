#!/usr/bin/env node
// Run from a book root. The build scripts in each book call these commands.
import { spawnSync } from 'node:child_process';
import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';

const [command, ...args] = process.argv.slice(2);
const commands = {
  async site() {
    const { run, siteStages } = await import('./pipeline.mjs');
    run(siteStages(args));
  },
  async pipeline() { (await import("./pipeline.mjs")).pipeline(args[0], args[1], args[2] === "--plan"); },
  async 'check-docx'() {
    if (!args.length) throw new Error('Usage: myst-tools check-docx FILE.docx [...]');
    const { checkDocx } = await import('./check-docx.mjs');
    for (const output of args) await checkDocx(output);
    console.log('Verified ' + args.length + ' docx files.');
  },
  async 'check-toolchain'() {
    (await import('./check-toolchain.mjs')).checkToolchain();
  },
  'fetch-exports'() {
    const script = fileURLToPath(new URL('./fetch-exports.sh', import.meta.url));
    const { status, error } = spawnSync('bash', [script, ...args], { stdio: 'inherit' });
    if (error) throw error;
    process.exitCode = status ?? 1;
  },
  async 'export-metadata'() {
    const [action, slug] = args;
    if (!['prepare', 'write'].includes(action) || !/^[a-zA-Z0-9_-]+$/.test(slug ?? '')) {
      throw new Error('Usage: myst-tools export-metadata prepare|write SLUG');
    }
    const { writeMetadata, prepareDownloads } = await import('./export-metadata.mjs');
    (action === 'write' ? writeMetadata : prepareDownloads)(process.cwd(), slug);
  },
  verify: () => import('./verify-myst.mjs'),
  async structure() {
    (await import('./structure.mjs')).run(args);
  },
  async rendered() {
    (await import('./rendered.mjs')).run();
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
  console.error('Usage: myst-tools site [options] | pipeline TASK COMMAND | verify | structure | rendered | pwa | check-site | check-toolchain | check-docx | export-metadata | fetch-exports | photos photo.jpg [...]');
  process.exit(2);
}
await commands[command]();
