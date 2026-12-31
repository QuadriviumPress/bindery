import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import jsonschema
from scripts import eleventy as fleet


class ContractTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        # Catalog facts are looked up by folder name.
        self.book = Path(directory.name) / 'astronomy'
        self.book.mkdir()
        for path in ['.gitmodules', 'volumes.njk', 'eleventy.config.js']:
            (self.book / path).write_text('configureBook(')
        self.scripts = {'update:vendor': 'prepare', 'verify': 'test'}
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

    def test_layers_and_catalog_facts(self):
        found = fleet.layers('mecmath-vector-calculus', 'latex', self.rules)
        self.assertEqual(found[:3], ['all', 'converted', 'latex'])
        self.assertIn('mecmath-calculus', found)
        self.assertNotIn('mecmath-calculus', fleet.layers('mecmath-trigonometry', 'latex', self.rules))
        self.assertEqual(fleet.layers('college-physics-textbook', 'markdown', self.rules), ['all', 'markdown'])
        facts = fleet.facts('astronomy', 'cnxml')
        self.assertEqual(facts['siteUrl'], 'https://quadriviumpress.com/astronomy/')
        self.assertEqual(facts['author'], 'OpenStax')

    def test_every_layer_is_used_without_overlap(self):
        used = set()
        for name in fleet.catalog():
            family = 'markdown' if name == 'college-physics-textbook' else (
                'cnxml' if name == 'astronomy' or name.endswith('-bundle') else 'latex')
            used.update(fleet.layers(name, family, self.rules))
            fleet.owned(name, family, self.rules)
        for folder in fleet.FILES.iterdir():
            self.assertIn(folder.name, used)

    def test_repeated_files_are_reported(self):
        rows = []
        for name in ('astronomy', 'calculus-bundle'):
            book = self.book.parent / name
            (book / 'lib').mkdir(parents=True)
            (book / 'lib/copy.js').write_text('same')
            (book / 'lib/own.js').write_text(name)
            (book / 'pages.njk').write_text('managed')
            subprocess.run(['git', 'init', '-q'], cwd=book, check=True)
            subprocess.run(['git', 'add', 'lib', 'pages.njk'], cwd=book, check=True)
            rows.append({'book': name, 'profile': {'family': 'cnxml'}})
        self.assertEqual(fleet.duplicates(self.book.parent, rows, []),
                         ['lib/copy.js is identical in astronomy, calculus-bundle'])
        self.assertEqual(fleet.duplicates(self.book.parent, rows, ['lib/*']), [])

    def test_unknown_override(self):
        self.rules['families']['latex']['ignore'] = True
        with self.assertRaises(jsonschema.ValidationError):
            jsonschema.validate(self.rules, fleet.read(fleet.CONFIG / 'schema.json'))

    def write_package(self):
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
        return package, lock

    def test_sync_preview_repeat_and_conflict(self):
        package, lock = self.write_package()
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

    def test_packed_cli_installs_without_bindery(self):
        # Only install the two packages under test, with no registry access.
        pkg = {'scripts': {'build': 'eleventy'}, 'devDependencies': {}}
        lock = {'lockfileVersion': 3, 'packages': {'': {'devDependencies': {}}}}
        (self.book / 'package.json').write_text(json.dumps(pkg))
        (self.book / 'package-lock.json').write_text(json.dumps(lock))
        fleet.sync(self.book, {'family': 'markdown'}, apply=True)
        subprocess.run(['npm', 'ci', '--ignore-scripts', '--offline', '--no-audit', '--no-fund',
                        '--cache', str(self.book.parent / 'cache')], cwd=self.book, check=True)
        binary = self.book / 'node_modules/.bin/eleventy-tools'
        help_text = subprocess.check_output([binary, '--help'], cwd=self.book, text=True)
        self.assertIn('release', help_text)
        subprocess.run(['node', '--input-type=module', '-e',
                        'import { addReader } from "@quadriviumpress/eleventy-reader"'],
                       cwd=self.book, check=True)

    def test_registry_migration(self):
        package, lock = self.write_package()
        profile = {'family': 'markdown'}
        fleet.sync(self.book, profile, apply=True)
        tools = '@quadriviumpress/eleventy-tools'
        entries = fleet.read(lock)['packages']
        self.assertEqual(entries['node_modules/' + tools]['bin'], {'eleventy-tools': 'cli.js'})
        expected = {key.removeprefix('node_modules/') + '@' + value['version']: value['integrity']
                    for key, value in entries.items() if key.startswith('node_modules/@quadriviumpress/')}
        before = {p: p.read_bytes() for p in self.book.rglob('*') if p.is_file()}
        with patch.object(fleet, 'registry_integrity', return_value='wrong') as check:
            changes, conflicts = fleet.sync(self.book, profile, registry=True)
            self.assertIn('remove .bindery/eleventy-tools.tgz', changes)
            self.assertFalse(conflicts)
            check.assert_not_called()
            with self.assertRaisesRegex(ValueError, 'npm integrity differs'):
                fleet.sync(self.book, profile, apply=True, registry=True)
            self.assertEqual(before, {p: p.read_bytes() for p in self.book.rglob('*') if p.is_file()})

        with patch.object(fleet, 'registry_integrity', side_effect=expected.__getitem__) as check:
            fleet.sync(self.book, profile, apply=True, registry=True)
            self.assertEqual(check.call_count, len(expected))
        self.assertEqual(fleet.sync(self.book, profile), ([], []))
        self.assertFalse(list((self.book / '.bindery').glob('*.tgz')))
        self.assertEqual(fleet.read(package)['devDependencies'][tools], entries['node_modules/' + tools]['version'])
        checker = ['node', '.bindery/check.mjs']
        subprocess.run(checker, cwd=self.book, check=True)
        changed = fleet.read(lock)
        changed['packages']['node_modules/' + tools]['integrity'] = 'bad'
        lock.write_text(json.dumps(changed))
        result = subprocess.run(checker, cwd=self.book, capture_output=True, text=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn(tools, result.stderr)

    def test_registry_migration_preserves_local_changes(self):
        package, _ = self.write_package()
        profile = {'family': 'markdown'}
        fleet.sync(self.book, profile, apply=True)
        archive = self.book / '.bindery/eleventy-reader.tgz'
        archive.write_bytes(b'custom')
        pkg = fleet.read(package)
        pkg['devDependencies']['@quadriviumpress/eleventy-tools'] = 'file:local.tgz'
        package.write_text(json.dumps(pkg))
        _, conflicts = fleet.sync(self.book, profile, apply=True, registry=True)
        self.assertIn('.bindery/eleventy-reader.tgz', conflicts)
        self.assertIn('devDependencies.@quadriviumpress/eleventy-tools', conflicts)
        self.assertEqual(archive.read_bytes(), b'custom')
        self.assertEqual(fleet.read(package), pkg)

    def test_clean_only_ignored_outputs(self):
        def run(*args):
            return subprocess.run(args, cwd=self.book, check=True, capture_output=True, text=True).stdout

        run('git', 'init', '-q')
        (self.book / '.bindery').mkdir()
        (self.book / '.bindery/clean.mjs').write_bytes((fleet.CONFIG / 'clean.mjs').read_bytes())
        (self.book / '.gitignore').write_text(
            '_site/\ngenerated/\npdf-output/\nassets/pdf/\nassets/js/mathjax/\n'
            'node_modules/\n*.0\n*.log\n*.mpx\n*.mpt\n')
        outputs = ['_site/index.html', 'generated/figures/a.svg', 'pdf-output/a.pdf',
                   'assets/pdf/a.pdf', 'assets/js/mathjax/copied.js', 'mecmath-test/a.0',
                   'mecmath-test/a.log', 'mecmath-test/a.mpx', 'mecmath-test/a.mpt']
        tracked = ['assets/js/mathjax/reader.js']
        keep = tracked + ['node_modules/pkg/index.js', 'mecmath-test/a.mp', 'other/a.log',
                          'assets/pdf/notes.txt', 'search_index.json']
        for name in outputs + keep:
            path = self.book / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.touch()
        run('git', 'add', '-f', *tracked)
        cmd = ['node', '.bindery/clean.mjs']
        self.assertIn('_site', run(*cmd, '--dry-run'))
        self.assertTrue(all((self.book / name).exists() for name in outputs))
        run(*cmd)
        for name in outputs:
            self.assertFalse((self.book / name).exists(), name)
        for name in keep:
            self.assertTrue((self.book / name).exists(), name)
        self.assertEqual(run(*cmd), '')
