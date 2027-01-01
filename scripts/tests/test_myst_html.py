"""Offline checks for the source modules as installed in a book."""
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from types import SimpleNamespace
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.myst_media import assets


class HtmlImportTest(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        scripts = self.root / "scripts"
        scripts.mkdir()
        for source in ("libretexts", "html-archive"):
            for name, path in assets({"sourceFormat": source}).items():
                (self.root / name).write_bytes(path.read_bytes())
        self.enterContext(patch.object(sys, "path", [str(scripts), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        (scripts / "figure-alt.json").write_text("{}")
        sys.modules["libretexts_rules"] = SimpleNamespace(
            FOOTER_AUTHORS=("Author",), finish_math=str.strip,
            render_box=lambda kind, title, body: f"{kind}: {body}")

    def test_crawl_preserves_metadata_and_direct_children(self):
        base = "https://example.org/book"
        chapter = base + "/03%3A_Waves"
        section = chapter + "/3.E%3A_Review"
        book = {"title": "Waves", "edition": "3"}
        sys.modules["config"] = SimpleNamespace(
            BOOK=book, HTML_CACHE=self.root / "html", LIBRETEXTS_BASE=base,
            OUTLINE=self.root / "outline.json", USER_AGENT="test")
        import crawl_libretexts as crawler
        pages = {
            base: f'<a href="{chapter}">3: Waves</a><a href="{section}">Skip</a>',
            chapter: f'<a href="{section}">3.E: Review</a><a href="{section}#x">Duplicate</a>',
            section: "<p>Review</p>",
        }
        with patch.object(crawler, "fetch", side_effect=pages.__getitem__), \
                patch.object(crawler.time, "sleep"), redirect_stdout(StringIO()):
            outline = crawler.crawl()
        self.assertEqual(outline["book"], book)
        self.assertEqual(len(outline["chapters"]), 1)
        sections = outline["chapters"][0]["sections"]
        self.assertEqual([s["slug"] for s in sections], ["03-e-review"])
        self.assertEqual((self.root / "html" / sections[0]["cache"]).read_text(), pages[section])

    def test_section_counter_and_nested_delimiters(self):
        from html_to_myst import figure_enumerator, normalize_inline_math, scrub_pageindex
        caption = scrub_pageindex(r"Figure \(\PageIndex{2}\): Motion", "6.E")
        self.assertEqual(figure_enumerator(caption), ("6.E.2", "Motion"))
        self.assertEqual(normalize_inline_math(r"\[a + \(b\)\]"), "\n$$\na + b\n$$\n")
        self.assertEqual(normalize_inline_math(r"\(x\)"), "$x$")

    def test_chapter_question_uses_book_data(self):
        from indexed_html import chapter_question
        data = self.root / "scripts/chapter-questions.json"
        data.write_text('{"one.md": ["Why?", "Explanation."], "two.md": ["What?", ""]}')
        self.assertEqual(chapter_question(Path("chapters/one.md")),
                         "\n\n```{admonition} Why?\n:class: dropdown qp-review qp-chapter\n\nExplanation.\n```")
        with self.assertRaises(ValueError):
            chapter_question(Path("chapters/two.md"))

    def test_combined_pages_links_symbols_and_spans(self):
        from indexed_html import clean_math_text, convert_tables, discover_pages, rewrite_links
        (self.root / "index.html").write_text(
            '<ul id="toc-top-ul"><li><h3><a href="s02-data.html">Chapter 1: Data</a></h3>'
            '<a href="section.html">Section</a></li></ul>')
        (self.root / "s02-data.html").write_text(
            '<div id="book-content"><p id="x.y">Data</p><a href="section.html#x.y">X</a>'
            '<a href="section.html">More</a><a href="missing.html#z">Original</a>'
            '<table><tr><th colspan="2">Units</th></tr></table></div>')
        index, entries = discover_pages(self.root)
        targets, fallbacks = rewrite_links(index, entries, "https://example.org/")
        self.assertEqual(targets, {"x.y"})
        body = entries[0]["body"]
        self.assertEqual([a["href"] for a in body.select("a")], [
            "/chapters/ch-01-data.md#src-x-y", "/chapters/ch-01-data.md",
            "https://example.org/missing.html#z"])
        self.assertEqual(len(fallbacks), 1)
        convert_tables(body, lambda value, block: value)
        self.assertEqual([c.text for c in body.select("li li")], ["Units", "Units"])
        self.assertIn(":header-rows: 1", body.text)
        self.assertEqual(clean_math_text(r"\text{a·b}"), r"\text{a}\cdot \text{b}")
