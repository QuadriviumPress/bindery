"""Check that AVIF web copies stay traceable to their source JPEGs."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


class WebImageTest(unittest.TestCase):
    def setUp(self):
        shared = Path(__file__).resolve().parents[2] / "config/myst/shared"
        self.enterContext(patch.object(sys, "path", [str(shared), *sys.path]))
        self.enterContext(patch.dict(sys.modules))
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "images").mkdir()
        for name in ("photo.jpg", "photo.avif", "plain.jpg"):
            (self.root / "images" / name).write_bytes(name.encode())

    def test_only_local_images_with_a_copy_change(self):
        from web_images import displayed_sources, use_web_images, web_image_errors
        assets = {}
        text = ("![A](/images/photo.jpg) `images/photo.jpg` ![B](/images/plain.jpg) "
                "[Source](https://example.org/images/photo.jpg)")
        changed = use_web_images(self.root, text, assets)
        self.assertEqual(changed, "![A](/images/photo.avif) `images/photo.avif` ![B](/images/plain.jpg) "
                                  "[Source](https://example.org/images/photo.jpg)")
        self.assertEqual(use_web_images(self.root, changed, {}), changed)
        self.assertEqual(displayed_sources(["/images/photo.avif"], assets),
                         {"/images/photo.avif", "/images/photo.jpg"})
        self.assertEqual(web_image_errors(self.root, assets), [])

    def test_changed_copy_or_missing_source_is_reported(self):
        from web_images import use_web_images, web_image_errors
        assets = {}
        use_web_images(self.root, "/images/photo.jpg", assets)
        (self.root / "images/photo.avif").write_bytes(b"changed")
        (self.root / "images/photo.jpg").unlink()
        self.assertEqual(len(web_image_errors(self.root, assets)), 2)


if __name__ == "__main__":
    unittest.main()
