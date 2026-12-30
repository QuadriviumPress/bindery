// Parse all JavaScript in one process. Never import code from a book.
import { parse } from 'acorn';
import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';

const { files, minimum } = JSON.parse(readFileSync(0, 'utf8'));
const results = [];
function structural(key, value) {
  if (['start', 'end', 'loc'].includes(key) || (key === 'raw' && this.type === 'Literal')) return undefined;
  if (typeof value === 'bigint') return String(value);
  return value;
}

function visit(node, parent, file) {
  if (!node || typeof node !== 'object') return;
  if (Array.isArray(node)) {
    for (const child of node) visit(child, parent, file);
    return;
  }
  if (!node.type) return;
  if (['FunctionDeclaration', 'FunctionExpression', 'ArrowFunctionExpression'].includes(node.type)
      && node.loc.end.line - node.loc.start.line + 1 >= minimum) {
    const name = node.id?.name ?? parent.id?.name ?? parent.key?.name ?? '<anonymous>';
    const tree = JSON.stringify({ ...node, id: null }, structural);
    const digest = createHash('sha256').update(tree).digest('hex');
    results.push([digest, file, name, node.loc.start.line]);
  }
  for (const child of Object.values(node)) visit(child, node, file);
}

for (const [file, source] of files) {
  try {
    const tree = parse(source, {
      ecmaVersion: 'latest', locations: true,
      sourceType: file.endsWith('.cjs') ? 'commonjs' : 'module',
    });
    visit(tree, null, file);
  } catch (error) {
    results.push([null, file, error.message, error.loc?.line ?? 1]);
  }
}
console.log(JSON.stringify(results));
