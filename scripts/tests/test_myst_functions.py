"""Function-level reporting and fleet audit enforcement."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.myst_functions import FunctionScan
from lib.myst_duplication import inventory, purpose
import myst_sync


PYTHON = """def convert(value):
    total = 0
    for item in value:
        if item < 0:
            continue
        total += item
    if total > 10:
        return 10
    return total
"""
JS = """const convert = (value) => {
  let total = 0;
  for (const item of value) {
    if (item < 0) continue;
    total += item;
  }
  if (total > 10)
    return 10;
  return total;
};
"""


class FunctionTest(unittest.TestCase):
    def test_reviewed_variant_does_not_hide_a_duplicate(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        profiles = {"energyAndHumanAmbitions": {}, "thermodynamics": {}}
        for i, name in enumerate(profiles):
            book = root / name
            (book / "scripts").mkdir(parents=True)
            subprocess.run(["git", "init", "-q", book], check=True)
            (book / "package.json").write_text('{"name":"book"}')
            (book / "scripts/emit.py").write_text(f"EDITION = {i}\n\n\n" + PYTHON)
        report = list(inventory(root, profiles))
        variant = next(line for line in report if line.startswith("Variants "))
        self.assertTrue(purpose(variant))
        self.assertTrue(any("emit.py:4 (convert)" in line for line in report))
        with (patch.object(myst_sync, "contract", return_value=({}, profiles)),
              patch.object(myst_sync, "targets", return_value=profiles),
              patch.object(sys, "argv", ["myst_sync", "duplication", "--root", str(root)]),
              redirect_stdout(StringIO()) as output):
            self.assertEqual(myst_sync.main(), 0)
            self.assertIn("Review NEW Repeated function", output.getvalue())
        with patch.object(myst_sync, "ci_report", return_value=0), \
                patch.object(myst_sync.myst_migration, "status", side_effect=lambda *_: ([], [])), \
                patch.object(myst_sync.myst_preservation, "audit", return_value=[]), \
                patch.object(myst_sync, "rollout", return_value=([], 0)), redirect_stdout(StringIO()):
            self.assertEqual(myst_sync.fleet_audit(root, {"version": "1"}, profiles, []), 1)
            (root / "thermodynamics/scripts/emit.py").write_text(PYTHON.replace("10", "12"))
            self.assertEqual(myst_sync.fleet_audit(root, {"version": "1"}, profiles, []), 0)

    def test_baseline_binds_bodies_paths_names_and_multiplicity(self):
        original = FunctionScan({})
        original.add("a/scripts/x.py", PYTHON)
        key, = original.groups
        baseline = {key: ["a/scripts/x.py:convert", "b/scripts/y.py:other"]}
        for extra in ("", "a/scripts/x.py", "c/scripts/x.py"):
            scan = FunctionScan(baseline)
            scan.add("a/scripts/x.py", PYTHON)
            scan.add("b/scripts/y.py", "\n# shifted\n" + PYTHON.replace("convert", "other"))
            if extra:
                scan.add(extra, PYTHON)
            self.assertEqual(len(list(scan.findings())), 1)
            self.assertEqual(bool(scan.regressions), bool(extra))
        scan = FunctionScan(baseline)
        for book in ("a", "b"):
            scan.add(f"{book}/scripts/x.py", PYTHON.replace("10", "11"))
        list(scan.findings())
        self.assertEqual(len(scan.regressions), 1)
        self.assertEqual(scan.stale, {key})

    def test_javascript_ignores_comments_but_keeps_literals(self):
        scan = FunctionScan({})
        scan.add("a/scripts/a.mjs", "throw Error('never executed');\n" + JS)
        scan.add("b/scripts/b.cjs", JS.replace("convert", "scale").replace("0;", "0; // note"))
        scan.add("c/scripts/c.js", JS.replace("10", "99"))
        finding, = scan.findings()
        self.assertIn("a.mjs:2 (convert)", finding)
        self.assertIn("b.cjs:1 (scale)", finding)
        self.assertNotIn("c.js", finding)
        self.assertEqual(scan.regressions, [finding])

    def test_nested_methods_and_short_helpers(self):
        scan = FunctionScan({})
        for book in ("a", "b"):
            scan.add(f"{book}/scripts/module.py", "class Converter:\n" +
                     "".join("    " + line for line in PYTHON.splitlines(True)) +
                     "\ndef small():\n    return 4\n")
        self.assertEqual(len(list(scan.findings())), 1)

    def test_invalid_sources_are_reported(self):
        scan = FunctionScan({})
        scan.add("a/scripts/broken.py", "def broken(")
        scan.add("b/scripts/broken.mjs", "export function {")
        self.assertEqual(len(list(scan.findings())), 2)
        self.assertTrue(all("Cannot parse" in error for error in scan.errors))
