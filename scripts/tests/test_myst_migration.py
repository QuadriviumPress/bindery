"""Coordinated migrations name their target, scope and end."""
from contextlib import redirect_stdout
import copy
from datetime import date
from io import StringIO
import json
from pathlib import Path
import sys
import tempfile
import unittest

import jsonschema

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import myst_migration as migration
import myst_sync

PACKAGE = migration.PACKAGE
TODAY, LATE = date(2027, 1, 1), date(2027, 3, 1)
HOME = Path(__file__).resolve().parents[2]


class MigrationTest(unittest.TestCase):
    def setUp(self):
        self.base = json.loads((HOME / "config/myst/baseline.json").read_text())
        for key in ("migration", "transition", "previousPins", "previousToolchains"):
            self.base.pop(key, None)
        for spec in self.base["files"].values():
            spec.pop("previous", None)
        self.base["toolsVersion"] = "2.10.0"
        self.open = {"target": self.base["version"], "owner": "press", "deadline": "2027-02-01",
                     "repositories": ["book"], "packages": {PACKAGE: {"from": "2.9.0", "to": "2.10.0"}}}

    def outcome(self, book="book", version="2.9.0", today=TODAY):
        errors, review = [], []
        migration.package_errors(self.base, book, {PACKAGE: version}, {PACKAGE: "Update"}, errors, review, today)
        return bool(errors), bool(review)

    def test_older_release_needs_an_open_migration(self):
        self.assertEqual(self.outcome(), (True, False))
        self.base["migration"] = self.open
        self.assertEqual(self.outcome(), (False, True))
        self.assertEqual(self.outcome(book="other"), (True, False))
        self.assertEqual(self.outcome(version="2.8.0"), (True, False))
        self.assertEqual(self.outcome(version="2.9.3"), (False, True))
        for version in ("2.11.0", "^2.9.0", None):
            self.assertEqual(self.outcome(version=version), (True, False))
        self.assertEqual(self.outcome(today=LATE), (True, False))
        self.assertTrue(migration.accepts_earlier_styles(self.base, "book", TODAY))
        self.assertFalse(migration.accepts_earlier_styles(self.base, "other", TODAY))

    def test_contract_rules(self):
        self.assertEqual(migration.validate(self.base, ["book"]), [])
        legacy = {**self.base, "previousPins": {"mystmd": ["1.0.0"]}}
        self.assertIn("previousPins", str(migration.validate(legacy, ["book"])))
        self.base["migration"] = self.open
        schema = json.loads((HOME / "config/myst/contract.schema.json").read_text())
        jsonschema.validate({"baseline": self.base, "profiles": {}}, schema)
        self.assertEqual(migration.validate(self.base, ["book"]), [])
        self.assertTrue(migration.validate(self.base, ["other"]))
        for change in ({"target": "0.0.1"}, {"packages": {}},
                       {"packages": {PACKAGE: {"from": "2.9.0", "to": "2.11.0"}}},
                       {"packages": {PACKAGE: {"from": "2.10.0", "to": "2.10.0"}}}):
            changed = {**self.base, "migration": {**copy.deepcopy(self.open), **change}}
            self.assertTrue(migration.validate(changed, ["book"]))

    def test_completed_or_expired_migration_fails(self):
        self.base["migration"] = self.open
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "book").mkdir()
            manifest = root / "book/package.json"
            manifest.write_text(json.dumps({"devDependencies": {PACKAGE: "2.9.0"}}))
            self.assertEqual(migration.status(self.base, root, [], TODAY), (["book"], []))
            self.assertIn("passed", str(migration.status(self.base, root, [], LATE)[1]))
            self.assertIn("days away", str(migration.status(self.base, root, [], date(2026, 1, 1))[1]))
            manifest.write_text(json.dumps({"devDependencies": {PACKAGE: "2.10.0"}}))
            self.assertIn("converged", str(migration.status(self.base, root, [], TODAY)[1]))
            rows = [{"book": "book", "errors": [], "review": [], "changes": []}]
            output = StringIO()
            with redirect_stdout(output):
                self.assertEqual(myst_sync.fleet_audit(root, self.base, {}, rows), 1)
            self.assertIn("converged", output.getvalue())


if __name__ == "__main__":
    unittest.main()
