"""Check that the advisory scan and owned blocks preserve book customizations."""
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.myst_duplication import inventory
from lib.myst_infrastructure import DEPENDABOT, render
from lib.myst_shared import BLOCKS, adapter_errors, render_block
from lib.myst_sync import plan, sha


class SharedTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_blocks_are_idempotent_and_preserve_local_content(self):
        profile = {"figures": {"renderer": "3.11.2"}}
        for path, (start, end, _) in BLOCKS.items():
            with self.subTest(path=path):
                original = f"local header\n{start}\nold\n{end}\nlocal footer\n"
                expected = render_block(path, original, profile)
                self.assertEqual(expected, render_block(path, expected, profile))
                self.assertTrue(expected.startswith("local header\n"))
                self.assertTrue(expected.endswith("local footer\n"))
                for invalid in ("", original * 2, f"{end}\n{start}\n"):
                    with self.assertRaises(ValueError):
                        render_block(path, invalid, profile)
                (self.root / path).write_text(original)
                row = dict(changes=[path], errors=[], upgrades={}, toolchain={},
                           files={path: dict(sha256=sha(original.encode()), expected=sha(expected.encode()))})
                changes = plan(self.root, None, row, {}, profile)
                self.assertEqual(changes[self.root, path], (original.encode(), expected.encode()))

    def test_advisory_inventory(self):
        profiles = {"firstBook": {}, "secondBook": {}}
        for number, name in enumerate(profiles):
            book = self.root / name
            (book / "scripts").mkdir(parents=True)
            (book / ".github/workflows").mkdir(parents=True)
            subprocess.run(["git", "init", "-q", book], check=True)
            (book / "package.json").write_text(json.dumps({"name": name, "devDependencies": {"x": str(number)}}))
            (book / "scripts/copy.py").write_text(f"print('{name}')\n" * 15)
            (book / "scripts/variant.py").write_text(f"print({number})\n" * 15)
            (book / ".github/workflows/local.yml").write_text("jobs: {check: {steps: [{run: npm test}]}}")
        report = list(inventory(self.root, profiles))
        for prefix in ("Repeated script", "Repeated job steps", "Versions x", "Variants scripts/variant.py"):
            self.assertEqual(sum(line.startswith(prefix) for line in report), 1)

    def test_h5p_no_local_fallback(self):
        profile = {"capabilities": ["h5p"]}
        scripts = {"check:toolchain": "myst-tools check-toolchain", "h5p:prepare": "myst-prepare-h5p"}
        self.assertEqual(adapter_errors(self.root, profile, scripts), [])
        (self.root / "scripts").mkdir()
        (self.root / "scripts/prepare-h5p.mjs").touch()
        scripts["h5p:prepare"] = "node scripts/prepare-h5p.mjs"
        self.assertEqual(len(adapter_errors(self.root, profile, scripts)), 2)

    def test_workflow_inputs_are_checked_as_strings(self):
        profile = {"capabilities": ["figures"], "figures": {"python": "3.14"}}
        (self.root / ".github/workflows").mkdir(parents=True)
        (self.root / "scripts").mkdir()
        (self.root / "scripts/check-figures.sh").write_text(
            "exec bash node_modules/@quadriviumpress/myst-tools/check-figures.sh scripts/fig.py")
        workflow = self.root / ".github/workflows/figures.yml"
        workflow.write_text("""on: [pull_request]
jobs:
  check:
    uses: QuadriviumPress/bindery/.github/workflows/figures.yml@main
    with:
      python-version: '3.14'
""")
        self.assertFalse(adapter_errors(self.root, profile, {}))
        workflow.write_text(workflow.read_text().replace("3.14", "3.12"))
        self.assertTrue(adapter_errors(self.root, profile, {}))

    def test_dependabot_skips_only_the_shared_pins(self):
        template = "version: 2\nupdates:\n  - package-ecosystem: npm\n    directory: /\n"
        config = yaml.safe_load(render(DEPENDABOT, template, {"pip": True, "figures": {"renderer": "3.11.2"}}))
        npm, pip = config["updates"]
        ignored = {rule["dependency-name"] for rule in pip["ignore"]}
        self.assertNotIn("ignore", npm)
        self.assertLessEqual({"matplotlib", "numpy"}, ignored)
        self.assertNotIn("pillow", ignored)
        plain = yaml.safe_load(render(DEPENDABOT, template, {"pip": True}))
        self.assertNotIn("ignore", plain["updates"][1])

    def test_renderer_extras_and_source_pin(self):
        from lib.myst_shared import renderer_pins
        profile = {"renderer": "3.11.2"}
        default = renderer_pins(profile)
        self.assertIn("pillow==", default)
        self.assertNotIn("scipy", default)
        full = renderer_pins(dict(profile, headers=True, extras=["scipy", "brotli"]))
        self.assertNotIn("pillow==", full)
        self.assertIn("#sha256=", full)
        self.assertIn("scipy==", full)
        self.assertIn("brotli==", full)

    def test_backends_require_packages_that_ship_them(self):
        from lib.myst_package import requirements, PACKAGE, MEDIA
        profile = {"capabilities": [], "media": ["audio"], "workflows": {"deploy": {"setup-typst": True}}}
        pkg = {"scripts": {}, "devDependencies": {PACKAGE: "2.8.0", MEDIA: "1.3.0"}}
        def missing():
            return [e for e in requirements(self.root, profile, pkg) if "Selected backend" in e]
        self.assertEqual(len(missing()), 2)
        pkg["devDependencies"].update({PACKAGE: "2.9.0", MEDIA: "1.4.0"})
        self.assertEqual(missing(), [])
