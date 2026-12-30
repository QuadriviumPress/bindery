import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
import unittest

from lib.myst_preservation import problems, PINS
from myst_cruft import scan, classify
from pack_h5p import pack

spec = importlib.util.spec_from_file_location("source_archive", PINS.parent / "shared/source_archive.py")
archive = importlib.util.module_from_spec(spec)
spec.loader.exec_module(archive)


class PreservationTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.git("init", "-q")
        (self.root / "SOURCES.md").write_text("Source ledger\n")

    def git(self, *args):
        subprocess.run(["git", *args], cwd=self.root, check=True)

    def test_archive_round_trip_and_failed_update(self):
        page = self.root / "chapter.html"
        page.write_bytes(b"Original\r\n")
        (self.root / "index.html").write_text("Index")
        data = {"pages": [{"source": page.name, "source_sha256": hashlib.sha256(page.read_bytes()).hexdigest()}]}
        archive.preserve_pages(self.root, self.root, data)
        original = self.root / "source/originals.zip"
        pin = {"source/originals.zip": hashlib.sha256(original.read_bytes()).hexdigest()}
        self.assertEqual((archive.original_pages(self.root) / page.name).read_bytes(), page.read_bytes())
        page.write_text("Changed")
        with self.assertRaises(ValueError):
            archive.preserve_pages(self.root, self.root, data)
        self.assertEqual(list(problems(self.root, {}, pin)), [])
        original.write_bytes(b"broken")
        self.assertIn("changed preserved input", next(problems(self.root, {}, pin)))

    def test_inventory_handles_deleted_new_and_ignored_files(self):
        (self.root / ".gitignore").write_text("cache/\n")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-qm", "initial")
        (self.root / "SOURCES.md").unlink()
        (self.root / "cache").mkdir()
        (self.root / "cache/data").write_text("ignored")
        (self.root / "chapter.md").write_text("![example](images/sample.png)")
        (self.root / "images").mkdir()
        (self.root / "images/sample.png").write_bytes(b"test")
        files = {r["path"]: r for r in scan(self.root, None)}
        self.assertEqual(set(files), {".gitignore", "chapter.md", "images/sample.png"})
        self.assertEqual(files["images/sample.png"]["mentions"], 1)
        self.assertEqual(classify(files["images/sample.png"])[0], "KEEP")
        self.assertEqual({r["path"] for r in scan(self.root, "HEAD")}, {".gitignore", "SOURCES.md"})
        self.assertIn("missing source ledger", next(problems(self.root, {}, {})))

    def test_handwritten_activities_are_allowed(self):
        for name in ("custom", "ch01-chapter-review"):
            folder = self.root / "h5p/content" / name
            folder.mkdir(parents=True)
            (folder / "h5p.json").write_text("{}")
        errors = list(problems(self.root, {"quizGenerator": True}, {}))
        self.assertEqual(len(errors), 1)
        self.assertIn("ch01-chapter-review", errors[0])

    def test_runtime_is_reproducible_and_mirrors_are_pinned(self):
        source = self.root / "libs"
        (source / "Test-1.0").mkdir(parents=True)
        (source / "Test-1.0/library.json").write_text("{}")
        self.assertEqual(pack(source, self.root / "a.zip"), pack(source, self.root / "b.zip"))
        digests = {value for pins in json.loads(PINS.read_text()).values()
                   for name, value in pins.items() if name == "h5p/runtime-v1.zip"}
        self.assertEqual(len(digests), 1)
        self.assertIn(digests.pop(), (PINS.parent / "shared/quiz-runtime.mjs").read_text())
