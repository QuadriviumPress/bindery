#!/usr/bin/env python3
"""Swap AVIF references to JPEG originals for print, then restore Markdown."""
import json
from pathlib import Path
import sys

ROOT = Path.cwd()
STAMP = ROOT / "_build" / "print-images.json"
SKIP = {"node_modules", "_build", ".generated", "source", "work"}


def markdown_files():
    for path in ROOT.rglob("*.md"):
        if any(part in SKIP for part in path.relative_to(ROOT).parts):
            continue
        yield path


def jpeg_for(avif: Path) -> Path | None:
    for suffix in (".jpg", ".jpeg", ".JPG", ".JPEG"):
        candidate = avif.with_suffix(suffix)
        if candidate.exists():
            return candidate
    return None


def prepare():
    if STAMP.exists():
        raise SystemExit("Unrestored print sources. Run print-images.py restore first.")
    replacements = []
    for avif in ROOT.rglob("*.avif"):
        if any(part in SKIP for part in avif.relative_to(ROOT).parts):
            continue
        if jpeg := jpeg_for(avif):
            replacements.append((avif.name, jpeg.name))
    originals = {}
    edits = {}
    for md in markdown_files():
        text = md.read_text()
        new = text
        for avif, jpeg in replacements:
            new = new.replace(avif, jpeg)
        if new != text:
            originals[md.relative_to(ROOT).as_posix()] = text
            edits[md] = new
    STAMP.parent.mkdir(parents=True, exist_ok=True)
    STAMP.write_text(json.dumps(originals))
    try:
        for md, text in edits.items():
            md.write_text(text)
    except BaseException:
        restore()
        raise


def restore():
    if not STAMP.exists():
        return
    mapping = json.loads(STAMP.read_text())
    for rel, text in mapping.items():
        (ROOT / rel).write_text(text)
    STAMP.unlink()


if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else ""
    if action == "prepare":
        prepare()
    elif action == "restore":
        restore()
    else:
        raise SystemExit("Expected prepare or restore")
