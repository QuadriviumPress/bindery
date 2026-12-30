"""Exercise each catalog combination even when CI has no sibling checkouts."""
import copy
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from myst_drift import contract, targets
from myst_reference import reference
from lib.myst_infrastructure import DEPENDABOT, WORKFLOWS
from lib.myst_shared import render_block
from lib.myst_tools import OFFLINE, WORKER


class ReferenceTest(unittest.TestCase):
    def test_reference_matrix(self):
        base, profiles = contract()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in WORKFLOWS:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("jobs:\n  build:\n    with:\n      build-command: npm run build\n")
            (root / DEPENDABOT).write_text("version: 2\nupdates:\n")
            (root / WORKER).parent.mkdir()
            (root / WORKER).write_text("shared worker")
            (root / OFFLINE).write_text(base["themeColor"])
            for name, profile in targets(base, profiles).items():
                with self.subTest(book=name):
                    before = copy.deepcopy(profile)
                    result = reference(root, base, profile)
                    self.assertEqual(result, reference(root, base, profile))
                    self.assertEqual(before, profile)
                    self.assertEqual(result["files"][WORKER], "shared worker")
                    for path, text in result["blocks"].items():
                        self.assertEqual(text, render_block(path, text, profile))
                    for key in ("build", "check", "deploy"):
                        self.assertTrue(result["scripts"][key].endswith(
                            " && node scripts/keyboard.mjs && myst-tools check-site"))
                    self.assertIn("scripts/keyboard.mjs", result["files"])
                    if profile.get("printBackend") == "xelatex":
                        for package in ("texlive-xetex", "texlive-plain-generic", "texlive-fonts-recommended"):
                            self.assertIn(package, result["files"][".github/workflows/deploy.yml"])
                        deploy = result["scripts"]["deploy"]
                        self.assertLess(deploy.index("npm run build:pdf"), deploy.index("myst build --html"))
                    if name == base["template"]:
                        self.assertEqual(set(result["files"]), {DEPENDABOT, *WORKFLOWS, WORKER, OFFLINE, "scripts/keyboard.mjs"})
