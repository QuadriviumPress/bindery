const { test } = require('node:test');
const assert = require('node:assert/strict');
const { MystLinter } = require('../validation/lint-markdown');

test('simulation, table and code directives accept arguments while unknown directives still warn', () => {
  const linter = new MystLinter();
  const lines = ['simulation', 'openlyceum', 'phet', 'phet-legacy', 'code-cell', 'list-table', 'unknown']
    .map(name => '```{' + name + '} example');
  const issues = linter._checkMalformedDirectives(lines, 'chapter.md');
  assert.deepEqual(issues.map(issue => issue.line), [7]);
});

test('a clean run refreshes both reports and includes files without issues', t => {
  const fs = require('node:fs');
  const path = require('node:path');
  const { execFileSync } = require('node:child_process');
  const cwd = fs.mkdtempSync(path.join(require('node:os').tmpdir(), 'chapter-lint-'));
  t.after(() => fs.rmSync(cwd, { recursive: true, force: true }));
  fs.mkdirSync(path.join(cwd, 'content'));
  fs.writeFileSync(path.join(cwd, 'content/page.md'), '# Sample\n');
  execFileSync(process.execPath, [require.resolve('../validation/lint-markdown'), '--strict'], { cwd });
  const read = ext => fs.readFileSync(path.join(cwd, 'reports/lint_report.' + ext), 'utf8');
  assert.match(read('md'), /Total files checked: 1/);
  assert.deepEqual(JSON.parse(read('json')), { totalFiles: 1, totalIssues: 0, files: {} });
});
