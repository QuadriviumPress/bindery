import assert from 'node:assert/strict';
import test from 'node:test';
import plugin from '../reader-navigation.mjs';

test('only Word exports omit navigation blocks', t => {
  const original = process.argv;
  t.after(() => { process.argv = original; });
  const navigation = { type: 'block', data: { tags: ['no-docx'] } };
  const content = { type: 'block', data: { tags: ['no-pdf'] } };
  const paragraph = { type: 'paragraph' };
  for (const format of ['--html', '--pdf', '--docx']) {
    process.argv = ['node', 'myst', 'build', format];
    const tree = { children: [navigation, content, paragraph] };
    plugin.transforms[0].plugin()(tree);
    assert.deepEqual(tree.children, format === '--docx' ? [content, paragraph] : [navigation, content, paragraph]);
  }
});
