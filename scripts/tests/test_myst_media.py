import unittest
from lib.myst_media import START, END, styles, assets


class MediaTest(unittest.TestCase):
    def test_owned_css(self):
        profile = {"media": ["simulation"]}
        css = styles(profile, "before" + START + "old" + END + "after")
        self.assertTrue(css.startswith("before"))
        self.assertTrue(css.endswith("after"))
        self.assertIn(".simulation-placeholder", css)
        self.assertNotIn(".animation-frame", css)
        self.assertEqual(styles(profile, css), css)
        with self.assertRaises(ValueError):
            styles(profile, css + END)
        self.assertFalse(assets(profile))
        self.assertIn("h5p/embed.html", assets({"media": ["h5p"]}))
