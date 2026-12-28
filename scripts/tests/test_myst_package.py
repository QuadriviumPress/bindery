"""Verify distribution integrity and independent capability requirements."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import myst_package as tools
from lib.myst_sync import sha


class PackageTest(unittest.TestCase):
    def test_vendored_and_published_releases(self):
        tools.verify_package({"toolsVersion": tools.META["version"]})
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            path = book / tools.VENDOR
            path.parent.mkdir()
            path.write_bytes(b"reviewed archive")
            manifest = {"devDependencies": {tools.PACKAGE: tools.SPEC}}
            entry = dict(version="2.2.0", resolved=tools.SPEC, integrity=tools.integrity(path.read_bytes()))
            lock = {"": manifest, "node_modules/" + tools.PACKAGE: entry}
            with self.assertRaisesRegex(ValueError, "Unrecognized"):
                tools.package_status(book, manifest, lock, [])
            self.assertIn("Replace", tools.package_status(book, manifest, lock, [sha(path.read_bytes())]))
            path.write_bytes(b"edited")
            with self.assertRaisesRegex(ValueError, "lockfile"):
                tools.package_status(book, manifest, lock, [])

            def published(release, **changes):
                manifest["devDependencies"][tools.PACKAGE] = release
                entry.update(version=release, integrity="sha512-x",
                             resolved=f"https://registry.npmjs.org/{tools.PACKAGE}/-/myst-tools-{release}.tgz")
                entry.update(changes)
                return tools.package_status(book, manifest, lock, [])

            with patch.dict(tools.META, version="2.10.0"):
                self.assertIsNone(published("2.10.0"))
                self.assertIn("from 2.9.0 to 2.10.0", published("2.9.0"))
                for version, changes, message in (
                        ("2.11.0", {}, "not supported"), ("1.9.0", {}, "not supported"),
                        ("^2.10.0", {}, "exact"), ("2.10.0", {"version": "2.9.0"}, "published release"),
                        ("2.10.0", {"resolved": "https://example.org/x.tgz"}, "published release")):
                    with self.assertRaisesRegex(ValueError, message):
                        published(version, **changes)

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
