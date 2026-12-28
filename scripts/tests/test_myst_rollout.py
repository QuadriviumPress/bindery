"""Exercise package rollout without network access."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import myst_rollout as rollout


class RolloutTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.book = self.root / "book"
        self.book.mkdir()
        self.base = {"toolsVersion": "2.5.0"}
        for path, data in self.files("2.4.0").items():
            (self.book / path).write_bytes(data)

    def files(self, version):
        key = rollout.PACKAGE
        pkg = {"devDependencies": {key: version}}
        entry = {"version": version, "integrity": "sha512-test",
                 "resolved": f"https://registry.npmjs.org/{key}/-/myst-tools-{version}.tgz"}
        lock = {"packages": {"": pkg, "node_modules/" + key: entry}}
        return {"package.json": json.dumps(pkg).encode(), "package-lock.json": json.dumps(lock).encode()}

    @patch.object(rollout, "registry")
    @patch.object(rollout, "upgrade")
    def test_status_and_plan(self, upgrade, registry):
        self.assertEqual(rollout.rollout(self.root, ["book"], self.base), ({}, 1))
        registry.assert_not_called()
        upgrade.return_value = self.files("2.5.0")
        registry.return_value = "sha512-wrong"
        with self.assertRaisesRegex(ValueError, "integrity mismatch"):
            rollout.rollout(self.root, ["book"], self.base, True)
        registry.return_value = "sha512-test"
        changes, count = rollout.rollout(self.root, ["book"], self.base, True)
        self.assertEqual((len(changes), count), (2, 1))
        self.assertEqual(upgrade.call_args.args[1], {rollout.PACKAGE: "2.5.0"})
        self.assertEqual((self.book / "package.json").read_bytes(), self.files("2.4.0")["package.json"])
