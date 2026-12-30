"""Check shared rendering contracts without installing the book renderers."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib.myst_media import assets


class FigureTest(unittest.TestCase):
    def setUp(self):
        shared = Path(__file__).resolve().parents[2] / "config/myst/shared"
        self.enterContext(patch.object(sys, "path", [str(shared), *sys.path]))
        self.enterContext(patch.dict(sys.modules))

    def test_selected_modules(self):
        self.assertIn("scripts/figures/figure_output.py", assets({"capabilities": ["figures"]}))
        self.assertIn("scripts/svg_shapes.py", assets({"sourceFormat": "html-index"}))
        self.assertNotIn("scripts/svg_shapes.py", assets({"sourceFormat": "html-archive"}))
        self.assertNotIn("scripts/pdf_figures.py", assets({"sourceFormat": "pdf-glyphs"}))

    def test_export_settings_and_cleanup(self):
        import figure_output
        mpl = Mock()
        sys.modules["matplotlib"] = mpl
        with tempfile.TemporaryDirectory() as folder:
            fig = Mock()
            path = Path(folder) / "nested/plot.svg"
            self.assertEqual(figure_output.save_svg(fig, path, dpi=300), path)
            self.assertTrue(path.parent.is_dir())
            fig.savefig.assert_called_once_with(
                path, format="svg", bbox_inches="tight", pad_inches=0.12,
                dpi=300, metadata={"Date": "2026-01-01"})
            mpl.pyplot.close.assert_called_once_with(fig)
            fig.savefig.side_effect = OSError("write failed")
            with self.assertRaises(OSError):
                figure_output.save_svg(fig, path, pad=0.08, metadata={"Date": None})
            self.assertEqual(mpl.pyplot.close.call_count, 2)
            self.assertEqual(fig.savefig.call_args.kwargs["metadata"], {"Date": None})

    def test_shapes_preserve_precision_and_optional_attributes(self):
        from svg_shapes import SvgShapes
        drawing = SvgShapes()
        drawing.parts = []
        drawing.rect(1, 2, 3, 4, fill="white", stroke="black", width=1, rx=2)
        drawing.coordinate_format = ".1f"
        drawing.line(1.23, 2, 3, 4, color="blue", width=1, arrow=True, dash="8 7")
        drawing.circle(0, 1, 2, fill="red", stroke="none", width=0)
        drawing.path("M0 0", fill="none", stroke="black", width=2, join="round")
        rect, line, circle, path = map(ET.fromstring, drawing.parts)
        self.assertEqual((rect.get("x"), rect.get("rx")), ("1", "2"))
        self.assertEqual((line.get("x1"), line.get("stroke-dasharray")), ("1.2", "8 7"))
        self.assertEqual(line.get("marker-end"), "url(#arrow)")
        self.assertEqual(circle.get("r"), "2.0")
        self.assertEqual(path.get("stroke-linejoin"), "round")

    def test_pdf_caption_bounds_and_svg_fallback(self):
        sys.modules.update(pymupdf=Mock(), PIL=Mock())
        import pdf_figures as pdf
        data = {"pages": [{"index": 0, "blocks": [
            {"kind": "caption", "captionkind": "figure", "number": "1.2",
             "bbox": [520, 35, 540, 90], "art": [[0, 0, 600, 100]]},
        ]}]}
        with tempfile.TemporaryDirectory() as folder:
            def svg(doc, page, rect, path):
                self.assertEqual(rect, (14, 30, 518, 100))
                Path(path).write_text("<svg/>")

            with patch.multiple(pdf, trim=lambda page, rect: rect, dominant_image=lambda *_: None,
                                write_svg=svg, write_png=Mock(), SVG_BUDGET=2):
                count = pdf._render_pages([object()], data, folder, 530, 4, None, False)
                self.assertEqual(count, 1)
                pdf.write_png.assert_called_once()
                self.assertFalse((Path(folder) / "fig-1-2.svg").exists())
                self.assertEqual(data["pages"][0]["blocks"][0]["image"], "fig-1-2.png")
