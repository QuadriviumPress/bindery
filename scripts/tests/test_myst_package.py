"""Verify distribution integrity and independent capability requirements."""
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import myst_package as tools
from lib.myst_sync import preview, sha


class PackageTest(unittest.TestCase):
    def test_archive_and_pinned_upgrade(self):
        tools.verify_package({"toolsVersion": tools.META["version"]})
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            path = book / tools.VENDOR
            path.parent.mkdir()
            path.write_bytes(tools.ARCHIVE.read_bytes())
            manifest = {"devDependencies": {tools.PACKAGE: tools.SPEC}}
            entry = dict(version=tools.META["version"], resolved=tools.SPEC,
                         integrity=tools.integrity(path.read_bytes()))
            lock = {"": manifest, "node_modules/" + tools.PACKAGE: entry}
            self.assertEqual(tools.package_status(book, manifest, lock, []), "match")
            path.write_bytes(b"older release")
            with self.assertRaisesRegex(ValueError, "lockfile"):
                tools.package_status(book, manifest, lock, [])
            entry.update(integrity=tools.integrity(path.read_bytes()), version="1.9.0")
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                tools.package_status(book, manifest, lock, [])
            approved = [sha(path.read_bytes())]
            self.assertEqual(tools.package_status(book, manifest, lock, approved), "migration")
            self.assertIn(approved[0], preview({(book, tools.VENDOR): (path.read_bytes(), tools.ARCHIVE.read_bytes())}))

    def test_composition(self):
        schema = json.loads((tools.HOME / "config/myst/contract.schema.json").read_text())
        capabilities = schema["properties"]["profiles"]["additionalProperties"]["properties"]["capabilities"]
        self.assertEqual(set(capabilities["items"]["enum"]), set(tools.RULES) - {"standard"})
        profile = {"capabilities": ["pdf", "notation", "h5p", "execution"]}
        pkg = {"scripts": {"pdf": "local export", "notation:render": "local renderer"}}
        with tempfile.TemporaryDirectory() as tmp:
            errors = tools.requirements(Path(tmp), profile, pkg)
        self.assertFalse(any(msg.startswith("pdf ") for msg in errors))
        self.assertIn("notation requires dependencies vexflow", errors)
        self.assertIn("notation requires scripts notation:check", errors)
        self.assertIn("h5p requires npm run h5p:prepare in verify", errors)
        self.assertIn("execution requires deploy input install-ipykernel=True", errors)
