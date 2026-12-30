"""Check for lost source archives and accidentally tracked build output."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

PINS = Path(__file__).resolve().parents[2] / "config/myst/preserved-inputs.json"


def problems(book, profile, pins):
    ledger = book / "SOURCES.md"
    if ledger.is_symlink() or not ledger.is_file() or not ledger.read_text().strip():
        yield f"{book.name}: missing source ledger"
    for name, expected in pins.items():
        f = book / name
        if f.is_symlink() or not f.is_file() or hashlib.sha256(f.read_bytes()).hexdigest() != expected:
            yield f"{book.name}: missing or changed preserved input {name}"
    paths = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=book, text=True
    )
    for name in filter(None, paths.split("\0")):
        if not (book / name).is_file():
            continue
        if profile.get("quizGenerator") and re.match(r"h5p/content/ch\d+-chapter-review/", name):
            yield f"{book.name}: generated activity {name}"
        if "source/originals.zip" in pins and re.fullmatch(r"source/[^/]+\.html", name):
            yield f"{book.name}: loose copy of archived source {name}"
        if name.startswith("h5p/libraries/") and "/documentation/" in name.lower():
            yield f"{book.name}: H5P development documentation {name}"


def audit(root, profiles):
    pins = json.loads(PINS.read_text())
    for name, profile in profiles.items():
        try:
            yield from problems(root / name, profile, pins.get(name, {}))
        except (OSError, ValueError, subprocess.CalledProcessError) as exc:
            yield f"{name}: preservation check failed: {exc}"
