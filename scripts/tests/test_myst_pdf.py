"""Exercise the managed PDF modules without a PDF library or book checkout."""
from collections import Counter
from pathlib import Path
import re
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from lib.myst_media import assets

SHARED = Path(__file__).resolve().parents[2] / "config/myst/shared"


class PdfTest(unittest.TestCase):
    def setUp(self):
        paths = patch.object(sys, "path", [str(SHARED), *sys.path])
        paths.start()
        self.addCleanup(paths.stop)
        modules = patch.dict(sys.modules)
        modules.start()
        self.addCleanup(modules.stop)

    def test_profile_selection(self):
        glyphs = assets({"sourceFormat": "pdf-glyphs"})
        blocks = assets({"sourceFormat": "pdf-blocks"})
        self.assertEqual(set(glyphs), {"scripts/math_glyphs.py", "scripts/pdf_math.py"})
        self.assertEqual(set(blocks), set(glyphs) | {
            "scripts/pdf_equations.py", "scripts/pdf_blocks.py",
            "scripts/pdf_text.py", "scripts/pdf_layout.py", "scripts/pdf_figures.py",
        })
        self.assertTrue(all(path.is_file() for path in blocks.values()))

    def test_equation_callbacks_and_nested_bars(self):
        from pdf_equations import render_fraction_region
        from pdf_math import LineRenderer

        renderer = LineRenderer(lambda font: font, lambda ch: True,
                                lambda chars: [(c, ()) for c in chars],
                                lambda ch: "", lambda atoms: "".join(a[0].c for a in atoms))
        chars = [SimpleNamespace(c=c, font="math", x=5, w=1, y=y, size=10)
                 for c, y in zip("abc", (1, 5, 12))]
        self.assertEqual(renderer.render_line(chars[:1]), "$a$")
        self.assertEqual(renderer.render_line(chars[:1], math_renderer=lambda run: "[svg]"), "[svg]")
        result = render_fraction_region(chars, [(2, 3, 8), (0, 9, 10)],
                                        renderer.render_math_only, str.strip)
        self.assertEqual(result, r"\frac{\frac{a}{b}}{c}")

    def test_fragments_stay_in_their_columns(self):
        sys.modules["mathtext"] = SimpleNamespace(
            FLAT_FONTS=set(), font_class=lambda font: font,
            _is_mathchar=lambda ch: False, render_line=lambda chars: "")
        from pdf_layout import Char, Fragment

        class Frag(Fragment):
            body_size = 10

        sys.modules["layout"] = SimpleNamespace(
            Frag=Frag, HEADER_Y=20, FOOTER_Y=700, LEADING=12, SIZE_BODY=10,
            CAPTION_RE=re.compile(r"^(Figure|Table) (\d+\.\d+):"))
        from pdf_blocks import caption_blocks, merge_baselines

        def fragment(text, x, y, column="main"):
            return Frag([Char(text, x, y, 10, "text")], (x, y-10, x+10, y), column)

        merged = merge_baselines([fragment("1.2:", 15, 50), fragment("Figure", 0, 50),
                                  fragment("note", 80, 50, "margin"), fragment("detail", 0, 62)])
        captions, used = caption_blocks(merged)
        self.assertEqual(captions[0]["number"], "1.2")
        self.assertEqual([f.raw for f in captions[0]["frags"]], ["Figure 1.2:", "detail"])
        self.assertEqual([f.raw for i, f in enumerate(merged) if i not in used], ["note"])

    def test_prose_cleanup_respects_math_and_reference_conventions(self):
        from pdf_text import join_lines, link_references

        self.assertEqual(join_lines(["inter-", "nal"], Counter(internal=1)), "internal")
        self.assertEqual(join_lines(["well-", "known"], Counter({"well-known": 1})), "well-known")
        result = link_references("Eq. 1/2 and $Eq. 1/2$", {"eq-1-2"},
                                 patterns=[(re.compile(r"(Eq\.) (\d+/\d+)"), "eq")],
                                 slug=lambda prefix, n: prefix + "-" + n.replace("/", "-"))
        self.assertEqual(result, "[Eq. 1/2](#eq-1-2) and $Eq. 1/2$")
