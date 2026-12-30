import json
import subprocess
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
        version = self.rules['eleventy']
        dependencies = {'@11ty/eleventy': version}
        package.write_text(json.dumps({
            'scripts': {'build': 'eleventy'}, 'devDependencies': dependencies,
            'packageManager': self.rules['packageManager'],
        }))
        lock = self.book / 'package-lock.json'
        lock.write_text(json.dumps({'packages': {
            '': {'devDependencies': dependencies},
            'node_modules/@11ty/eleventy': {'version': version},
        }}))
        profile = {'family': 'markdown'}
        self.assertTrue(fleet.sync(self.book, profile)[0])
        self.assertNotIn('book:check', fleet.read(package)['scripts'])
        fleet.sync(self.book, profile, True)
        self.assertEqual(fleet.sync(self.book, profile), ([], []))
        checker = ['node', '.bindery/check.mjs']
        subprocess.run(checker, cwd=self.book, check=True)
        original = lock.read_bytes()
        changed = fleet.read(lock)
        changed['packages']['node_modules/@quadriviumpress/eleventy-reader']['integrity'] = 'bad'
        lock.write_text(json.dumps(changed))
        result = subprocess.run(checker, cwd=self.book, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('@quadriviumpress/eleventy-reader', result.stderr)
        lock.write_bytes(original)
        target = self.book / 'scripts/verify-site.mjs'
        target.write_text('custom')
        self.assertTrue(fleet.sync(self.book, profile, True)[1])
        self.assertEqual(target.read_text(), 'custom')
        result = subprocess.run(checker, cwd=self.book, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('scripts/verify-site.mjs', result.stderr)
