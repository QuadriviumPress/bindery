import unittest
from lib.myst_media import START, END, styles, assets


class MediaTest(unittest.TestCase):
    def test_chapter_validation_is_opt_in(self):
        checks = assets({"chapterValidation": True})
        self.assertIn("scripts/validation/validate-alt-text.js", checks)
        self.assertIn("scripts/transform/standardize-labels.js", checks)
        self.assertIn("scripts/tests/directives.test.js", checks)
        self.assertNotIn("scripts/config.json", checks)
        self.assertNotIn("scripts/build/check-downloads.js", checks)
        downloads = assets({"printBackend": "typst"})
        self.assertIn("scripts/build/check-downloads.js", downloads)
        self.assertTrue(all(p.is_file() for p in [*checks.values(), *downloads.values()]))

    def test_review_styles_without_media_plugin(self):
        before = "local\n/* Bindery quick review */old/* End Bindery quick review */\nmore"
        css = styles({}, before)
        self.assertIn("details.qp-review", css)
        self.assertTrue(css.startswith("local\n") and css.endswith("\nmore"))
        self.assertEqual(styles({}, css), css)
        with self.assertRaises(ValueError):
            styles({}, css + before)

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

    def test_generated_configuration(self):
        from lib.myst_media import render_yaml, YAML_START, YAML_END, preparation
        import yaml
        profile = {"media": ["animation", "h5p", "export"],
                   "localStatic": ["audio"]}
        text = render_yaml(profile, f"project:\n{YAML_START}\n{YAML_END}\n  title: Local\n")
        self.assertEqual(render_yaml(profile, text), text)
        data = yaml.safe_load(text)["project"]
        self.assertEqual(data["title"], "Local")
        self.assertEqual(data["static_files"], ["audio", "animations", ".generated/h5p"])
        self.assertTrue(data["plugins"][-2].endswith("/h5p.mjs"))
        self.assertTrue(data["plugins"][-1].endswith("/export.mjs"))
        hooks = preparation(profile)
        self.assertNotIn("preh5p:prepare", hooks)
        self.assertEqual(hooks["posth5p:prepare"], "node scripts/media-reader.mjs prepare")
        for key in ("postbuild", "postcheck", "postdeploy"):
            self.assertEqual(hooks[key], "node scripts/media-reader.mjs check")
        with self.assertRaises(ValueError):
            render_yaml(profile, "project: {}")

    def test_shared_audio(self):
        from lib.myst_media import configuration
        profile = {"media": ["audio", "export"]}
        plugins, static = configuration(profile)
        self.assertTrue(plugins[0].endswith("/myst-media/audio.mjs"))
        self.assertTrue(plugins[-1].endswith("/export.mjs"))
        self.assertEqual(static, ["audio", "audio-player.html"])
        self.assertTrue(assets(profile)["audio-player.html"].is_file())
        self.assertIn(".audio-player", styles(profile, START + END))
