"""Exercise installed MyST book tools in scratch directories without rebuilding books."""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from myst_drift import HOME, contract

WORKER = "node_modules/@quadriviumpress/myst-tools/pwa/service-worker.js"


def exercise(book, profile, base):
    with TemporaryDirectory() as folder:
        root = Path(folder)
        for path in (".github/workflows/ci.yml", ".github/workflows/deploy.yml"):
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(book / path, root / path)
        (root / "scripts").mkdir()
        shutil.copyfile(book / "scripts/site-check.json", root / "scripts/site-check.json")
        if (book / "h5p/embed.html").exists():
            (root / "h5p").mkdir()
            (root / "h5p/embed.html").touch()
        config = """project:
  title: Scratch book
  short_title: Scratch
  license: MIT
  github: owner/repo
  open_access: true
  toc:
    - file: index.md
    - title: Chapters
      children:
        - file: chapter.md
"""
        (root / "myst.yml").write_text(config)
        (root / "index.md").touch()

        def run(command, expected_error=None):
            result = subprocess.run([book / "node_modules/.bin/myst-tools", command], cwd=root, capture_output=True, text=True,
                                    env={**os.environ, "BASE_URL": "/test/book/"})
            if expected_error:
                if not result.returncode or expected_error not in result.stderr:
                    raise AssertionError(result.stderr or f"Expected {expected_error}")
            elif result.returncode:
                raise RuntimeError(result.stderr)

        run("verify", "Missing or external TOC file")
        (root / "chapter.md").touch()
        run("verify")
        (root / "myst.yml").write_text(config.replace("chapter.md", "./index.md"))
        run("verify", "Duplicate TOC file")
        (root / "myst.yml").write_text(config)
        (root / "images").mkdir()
        for logo in ("logo.svg", "logo.png"):
            if (book / "images" / logo).exists():
                shutil.copyfile(book / "images" / logo, root / "images" / logo)
                break
        out = root / "_build/html"
        (out / "build/h5p").mkdir(parents=True)
        (out / "h5p").mkdir()
        (out / "h5p/embed.html").write_text("keep")
        page = out / "index.html"
        page.write_text('<html><head></head><body><iframe src="/test/book/h5p/embed.html"></iframe></body></html>')
        run("pwa")
        html = page.read_text()
        # Exercise the PNG fallback using a valid icon from the first pass.
        if (root / "images/logo.svg").exists():
            (root / "images/logo.svg").unlink()
            shutil.copyfile(out / "icons/icon-512.png", root / "images/logo.png")
        run("pwa")
        manifest = json.loads((out / "manifest.webmanifest").read_text())
        color = profile.get("themeColor", base["themeColor"])
        h5p = "h5p" in profile["capabilities"]
        assert manifest["scope"] == manifest["start_url"] == "/test/book/"
        assert manifest["theme_color"] == color and color in (out / "offline.html").read_text()
        assert all((out / icon["src"].removeprefix("/test/book/")).is_file() for icon in manifest["icons"])
        assert (out / "service-worker.js").read_bytes() == (book / WORKER).read_bytes()
        assert page.read_text() == html and html.count("serviceWorker.register") == 1
        assert ('loading="lazy"' in html) == h5p
        assert (out / "build/h5p").exists() != h5p
        assert (out / "h5p/embed.html").read_text() == "keep"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HOME.parent)
    args = parser.parse_args()
    base, profiles = contract()
    for name, profile in {base["template"]: {"capabilities": []}, **profiles}.items():
        exercise(args.root.resolve() / name, profile, base)
        print(name, "verifier and PWA passed")
