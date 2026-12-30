import { cpSync, mkdirSync, rmSync, existsSync } from 'node:fs';

const kind = process.argv[2];
const root = 'assets/js/';
function copy(source, target) {
  cpSync('node_modules/' + source, root + target, { recursive: true });
}
if (kind === 'minisearch') {
  mkdirSync(root + 'vendor', { recursive: true });
  copy('minisearch/dist/es/index.js', 'vendor/minisearch.js');
} else if (['mml', 'tex'].includes(kind)) {
  const pieces = [kind + '-chtml.js', 'ui', 'a11y', 'sre', 'input'];
  if (kind === 'mml') pieces.push('output');
  for (const piece of pieces) {
    if (!existsSync('node_modules/mathjax/' + piece)) throw new Error('Missing ' + piece);
  }
  rmSync(root + 'mathjax', { recursive: true, force: true });
  mkdirSync(root + 'mathjax/fonts/mathjax-newcm-font', { recursive: true });
  for (const piece of pieces) copy('mathjax/' + piece, 'mathjax/' + piece);
  for (const part of ['chtml', 'chtml.js']) {
    copy('@mathjax/mathjax-newcm-font/' + part, 'mathjax/fonts/mathjax-newcm-font/' + part);
  }
} else {
  throw new Error('Expected tex, mml or minisearch');
}
