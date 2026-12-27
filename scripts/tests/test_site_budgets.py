"""Test the deployed path accounting used by the MyST asset budgets."""
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

CHECK = Path(__file__).resolve().parents[2] / 'packages/myst-tools/check-site.mjs'


class AssetBudgets(unittest.TestCase):
    def test_paths_and_limits(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            (root / 'scripts').mkdir()
            html = root / '_build/html'
            (html / 'build').mkdir(parents=True)
            (html / 'exports/chapters').mkdir(parents=True)
            (html / 'build/photo.jpg').write_bytes(b'123')
            (html / 'build/book.pdf').write_bytes(b'12345')
            (html / 'exports/chapters/one.docx').write_bytes(b'12')
            (html / 'public.json').write_text(json.dumps(['/photo.jpg', '/photo.jpg', '/book.pdf']))

            def run(**limits):
                (root / 'scripts/site-check.json').write_text(json.dumps(limits))
                return subprocess.run(['node', CHECK], cwd=root, capture_output=True, text=True)

            result = run(maxWebBytes=3, maxExportBytes=7, maxBytes=10)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn('web assets exceed', run(maxWebBytes=2).stderr)
            self.assertIn('export assets exceed', run(maxExportBytes=6).stderr)
            self.assertIn('Public assets exceed', run(maxBytes=9).stderr)
