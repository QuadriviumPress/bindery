import sys
import unittest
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

        from publication import verify, write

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

    def test_generation_isolated_and_invalidated(self):
        import subprocess
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from lib.myst_generate import generate

        with (
            TemporaryDirectory() as tmp,
            patch.object(Path, "home", return_value=Path(tmp)),
        ):
            book = Path(tmp) / "book"
            book.mkdir()
            subprocess.run(["git", "init", "-q"], cwd=book, check=True)
            (book / "source").write_text("manual")
            args = SimpleNamespace(
                kind="quizzes", check=True, force=False, book="book", dry_run=False
            )

            def stage(work, cmd, args):
                (work / "source").write_text("generated")

            def invoke():
                return generate(book, {"h5p:generate": "example"}, args, stage)

            self.assertIn("error", invoke())
            self.assertEqual((book / "source").read_text(), "manual")
            self.assertTrue(invoke()["cached"])
            (book / "source").write_text("new")
            self.assertFalse(invoke()["cached"])

    def test_report_escapes_evidence(self):
        from tempfile import TemporaryDirectory
        from unittest.mock import patch
        from lib.myst_report import record, report

        with (
            TemporaryDirectory() as tmp,
            patch.object(Path, "home", return_value=Path(tmp)),
        ):
            a = SimpleNamespace(
                root=Path(tmp), action="lint", output=Path(tmp), dry_run=False
            )
            record(a, dict(book="book", review=["<script>"]), 1, "abc")
            report(a, [dict(book="book", revision="def")])
            html = (a.output / "health.html").read_text()
            self.assertIn("&lt;script&gt;", html)
            self.assertIn("older revision", html)
