import tempfile
import unittest
from pathlib import Path

import jsonschema
from scripts import eleventy as fleet


class ContractTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.book = Path(directory.name)
        for path in ['.gitmodules', 'volumes.njk', 'eleventy.config.js']:
            (self.book / path).write_text('VERCEL')
        self.scripts = {'update:vendor': 'prepare', 'verify': 'test', 'postbuild': 'build-index.js'}
        self.rules = fleet.contract()

    def test_missing_preparation(self):
        self.assertEqual(fleet.resolve(self.book, self.scripts, self.rules)['family'], 'cnxml')
        del self.scripts['update:vendor']
        with self.assertRaisesRegex(ValueError, 'vendor'):
            fleet.resolve(self.book, self.scripts, self.rules)

    def test_conflict(self):
        (self.book / 'SUMMARY.md').touch()
        with self.assertRaisesRegex(ValueError, 'one source'):
            fleet.resolve(self.book, self.scripts, self.rules)

    def test_unknown_override(self):
        self.rules['families']['latex']['ignore'] = True
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(self.rules, fleet.read(fleet.CONFIG / 'schema.json'))

    def test_sync_preview_repeat_and_conflict(self):
        package = self.book / 'package.json'
        package.write_text('{"scripts":{},"devDependencies":{}}')
        (self.book / 'package-lock.json').write_text('{"packages":{"":{"devDependencies":{}}}}')
        profile = {'family': 'markdown'}
        self.assertTrue(fleet.sync(self.book, profile)[0])
        self.assertEqual(fleet.read(package)['scripts'], {})
        fleet.sync(self.book, profile, True)
        self.assertEqual(fleet.sync(self.book, profile), ([], []))
        target = self.book / 'scripts/verify-site.mjs'
        target.write_text('custom')
        self.assertTrue(fleet.sync(self.book, profile, True)[1])
        self.assertEqual(target.read_text(), 'custom')
