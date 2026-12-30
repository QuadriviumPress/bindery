import sys, unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from myst_ops import checks


class Operations(unittest.TestCase):
    def test_levels(self):
        for file, level in [
            ("chapter.md", "quick"),
            ("myst.yml", "standard"),
            ("animations/lib.js", "extended"),
            ("scripts/export.py", "comprehensive"),
        ]:
            args = SimpleNamespace(files=[file], level="auto", dry_run=True)
            row = checks(
                Path("sample"), {"capabilities": []}, {"check:figures": "test"}, args
            )
            self.assertEqual(row["level"], level)
            self.assertEqual(
                ["npm", "run", "check:figures"] in row["steps"],
                level in ("extended", "comprehensive"),
            )

    def test_editor(self):
        from lib.myst_editor import review

        text = "## Title\r\n#### The the\r\n  \r\nhard  \n~~~\n  \n~~~\n"
        clean, issues, _ = review(text, {})
        self.assertEqual(clean, text.replace("  \r\n", "\r\n"))
        self.assertEqual(len(issues), 3)

    def test_publication(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from publication import write, verify

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "index.html").write_text("Home")
            (root / "myst.search.json").write_text("[]")
            lock = {
                "packages": {
                    "node_modules/" + k: {"version": "1"}
                    for k in ["mystmd", "@quadriviumpress/myst-tools"]
                }
            }
            write(root, "abc", "def", lock)

            def fetch(url, timeout):
                return (root / url.split("?")[0].split("/")[-1]).open("rb")

            with patch("publication.urlopen", fetch):
                self.assertEqual(verify("https://example.org", "abc")["verified"], 2)
                with self.assertRaises(ValueError):
                    verify("https://example.org", "wrong")
                (root / "index.html").write_text("stale")
                with self.assertRaises(ValueError):
                    verify("https://example.org", "abc")
