const { describe, test } = require('node:test');
const assert = require('node:assert/strict');
const images = require('../validation/validate-images');

describe('unreferenced image scan', () => {

  test('both CLI entry points share one implementation', () => {
    assert.equal(require('../images/find-unreferenced'), images);
  });

  test('a failed build stops the scan before anything can be listed for deletion', t => {
    const log = t.mock.method(console, 'log', () => {});
    const failed = { stdout: '', stderr: 'build broke', returnCode: 1 };

    assert.throws(() => images.main(failed), /build broke/);
    assert.ok(!log.mock.calls.some(call => call.arguments[0] === '\n=== SAVING RESULTS ==='));
  });
});
