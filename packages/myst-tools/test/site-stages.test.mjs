import assert from 'node:assert/strict';
import test from 'node:test';
import { siteStages } from '../pipeline.mjs';

test('rendered export deployments check the generated content before reader installation', () => {
  assert.deepEqual(siteStages(['--check-links', '--rendered']), [
    ['myst', 'build', '--html', '--check-links'],
    ['myst-tools', 'rendered'],
    ['myst-tools', 'pwa'],
    ['myst-tools', 'check-site']
  ]);
});

test('site options preserve notebook execution and Optics download order', () => {
  assert.deepEqual(siteStages(['--strict', '--execute'])[0],
    ['myst', 'build', '--html', '--strict', '--execute', '--execute-parallel', '4']);
  assert.deepEqual(siteStages(['--copy-exports']).slice(1), [
    ['npm', 'run', 'copy-exports'], ['myst-tools', 'pwa'], ['myst-tools', 'check-site']
  ]);
  assert.throws(() => siteStages(['--unknown']), /Unknown site option/);
});
