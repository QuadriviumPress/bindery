from pathlib import Path
import runpy
import tempfile
import unittest
from unittest.mock import patch

module = runpy.run_path(str(Path(__file__).resolve().parents[2] / "packages/myst-tools/chapter_pdfs.py"))
ranges = module["ranges"]


def mark(kind, page):
    return [1, f"Heading {page}", page, {"nameddest": f"{kind}.{page}"}]


class ChapterPdfsTest(unittest.TestCase):
    def test_download_in_frontmatter_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "page.md"
            path.write_text("---\ndownloads:\n  - file: ../exports/ch-01.pdf\n---\n")
            with patch.object(Path, "open", return_value=path.open()):
                self.assertEqual(module["chapter_name"](Path("chapters/ch-01-s02-test.md")), "ch-01")
            path.write_text("---\ntitle: Contents\n---\n  - file: ../exports/ch-01.pdf\n")
            with patch.object(Path, "open", return_value=path.open()):
                self.assertIsNone(module["chapter_name"](Path("chapters/ch-002-contents.md")))

    def test_sections_share_a_range_without_front_matter_or_appendix(self):
        articles = [{"title": "Part I"}, {"file": "chapters/ch-01-s00-title.md"},
                    {"file": "chapters/ch-01-s01-example.md"}, {"file": "appendix.md"}]
        outline = [mark("part", 3), mark("chapter*", 4), mark("section", 5),
                   mark("chapter", 6), mark("chapter", 9)]
        with patch.dict(ranges.__globals__, chapter_name=lambda p: "ch-01" if p.stem.startswith("ch-") else None):
            groups, _ = ranges(articles, outline, 12)
        self.assertEqual(groups, {"ch-01": ("Heading 4", 3, 8)})

    def test_reject_stale_and_misaligned_exports(self):
        articles = [{"file": "chapters/ch-01-intro.md"}]
        for outline in ([], [mark("part", 4)], [mark("chapter", 2)], [mark("chapter", 15)]):
            with self.subTest(outline=outline), self.assertRaises(ValueError):
                ranges(articles, outline, 12)
