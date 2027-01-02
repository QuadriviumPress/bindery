from pathlib import Path
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import myst_cruft as cruft


class InventoryTests(unittest.TestCase):
    def test_editable_graphics_and_bundles_are_not_orphaned_renders(self):
        for name in ["score.ly", "part.sib", "graphic.ai", "form/XML/part.xml",
                     "score.mxl", "handout.pages/preview.jpg"]:
            row = dict(mode="100644", path="assets/graphics/" + name, mentions=0)
            self.assertEqual(cruft.classify(row)[0], "KEEP")
        self.assertEqual(cruft.classify({**row, "path": "assets/graphics/preview.jpg"})[0], "REVIEW")

    def test_indirect_references_use_the_scanned_revision(self):
        files = {
            "chapter.md": b"photo%281%29.avif\n:::{animation} wave\n:::{audio} note, chord\n",
            "images/photo(1).avif": b"",
            "images/photo(1).JPG": b"",
            "images/wave.svg": b"",
            "images/note.svg": b"",
            "images/chord.svg": b"",
            "demo.py": b'save(fig, "diagram")',
            "images/diagram.svg": b"",
            "images/unused.jpg": b"",
            "images/unused.avif": b"",
            "images/other/photo(1).jpg": b"",
        }
        entries = [(path, "100644", "", data) for path, data in files.items()]
        for revision, reader in [(None, "working"), ("abc", "committed")]:
            with self.subTest(reader=reader), patch.object(cruft, reader, return_value=entries):
                rows = cruft.scan(Path("book"), revision)
                review = [row["path"] for row in rows if cruft.classify(row)[0] == "REVIEW"]
                self.assertEqual(review, ["images/unused.jpg", "images/unused.avif",
                                          "images/other/photo(1).jpg"])
