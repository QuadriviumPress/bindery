#!/usr/bin/env node
// Run from a textbook root. Keep npm lifecycle hooks (especially prebuild
// figure conversion and postbuild search) and each book's own assertions.
import { spawnSync } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const usage = `Usage: eleventy-tools <command>
  assets | build | serve | verify | check | release
  vendor mml|tex|minisearch
  search
  pdf [--verify]
  print [--base-url URL]`;

const [command, ...args] = process.argv.slice(2);
if (command === '--help' || command === '-h') {
  console.log(usage);
  process.exit(0);
}

function run(program, ...argv) {
  const { status, error } = spawnSync(program, argv, { stdio: 'inherit' });
  if (error) throw error;
  if (status !== 0) process.exit(status ?? 1);
}

function npm(script) {
  const cli = process.env.npm_execpath;
  if (cli) run(process.execPath, cli, 'run', script);
  else run('npm', 'run', script);
}

function tool(name, ...options) {
  run(process.execPath, fileURLToPath(new URL('./' + name + '.js', import.meta.url)), ...options);
}

const valid = {
  assets: !args.length, build: !args.length, serve: !args.length,
  verify: !args.length, check: !args.length, release: !args.length,
  search: !args.length,
  vendor: args.length === 1 && ['mml', 'tex', 'minisearch'].includes(args[0]),
  pdf: !args.length || (args.length === 1 && args[0] === '--verify'),
  print: !args.length || (args.length === 2 && args[0] === '--base-url'),
};
if (!Object.hasOwn(valid, command) || !valid[command]) {
  console.error(usage);
  process.exit(2);
}

const { book } = await import('./book.js');
const { family } = book;
if (!['cnxml', 'latex', 'markdown'].includes(family)) throw new Error('Unknown family ' + family);
const markdown = family === 'markdown';
const pdf = family !== 'cnxml';

function assets() {
  if (!markdown) npm('update:vendor');
}

function build() {
  assets();
  npm('build');
  if (markdown) npm('generate:search-index');
}

function verify() {
  npm('verify');
  // Markdown already uses the shared verifier as its verify script.
  if (!markdown) run(process.execPath, 'scripts/verify-site.mjs');
}

function check() {
  npm('book:audit');
  build();
  verify();
}

switch (command) {
  case 'assets': assets(); break;
  case 'build': build(); break;
  case 'serve': assets(); npm('serve'); break;
  case 'verify': verify(); break;
  case 'check': check(); break;
  case 'release':
    check();
    if (pdf) {
      tool('pdf');
      check();
      tool('pdf', '--verify');
    }
    break;
  case 'vendor':
  case 'search':
  case 'pdf':
  case 'print':
    if ((command === 'print' && family !== 'latex') || (command === 'pdf' && !pdf)
        || (markdown && ['vendor', 'search'].includes(command))) {
      throw new Error(`${command} is unavailable for ${family}`);
    }
    tool(command, ...args);
}
