"""Write and verify the inventory of a Pages artifact using only Python stdlib."""

import datetime
import hashlib
import json
import sys
import time
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

NAME = "publication.json"


def digest(stream):
    return hashlib.file_digest(stream, "sha256").hexdigest()


def write(root, sha, bindery, lock):
    assets = {}
    for path in sorted(root.rglob("*")):
        name = path.relative_to(root).as_posix()
        if path.is_file() and name != NAME:
            with path.open("rb") as f:
                assets[name] = digest(f)
    if "index.html" not in assets:
        raise ValueError("Missing homepage")
    versions = {
        k: lock["packages"]["node_modules/" + k]["version"]
        for k in ("mystmd", "@quadriviumpress/myst-tools")
    }
    data = dict(
        revision=sha,
        bindery=bindery,
        versions=versions,
        built=datetime.datetime.now(datetime.timezone.utc).isoformat(),
        pages=sum(n.endswith("/index.html") or n == "index.html" for n in assets),
        assets=assets,
    )
    (root / NAME).write_text(json.dumps(data, indent=2) + "\n")


def verify(url, sha, expected=None, full=False):
    def read(name):
        if ".." in name.split("/") or name.startswith("/"):
            raise ValueError("Invalid asset name")
        return urlopen(
            url.rstrip("/") + "/" + quote(name) + "?revision=" + quote(sha), timeout=45
        )

    with read(NAME) as f:
        raw = f.read()
    if expected and hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("Manifest digest mismatch")
    data = json.loads(raw)
    if data["revision"] != sha:
        raise ValueError(f"Expected {sha}, found {data['revision']}")
    assets = data["assets"]
    selected = {"index.html"}
    for prefix, suffix in [
        ("", "/index.html"),
        ("", "myst.search.json"),
        ("", (".png", ".jpg", ".webp", ".svg")),
        ("animations/", ".js"),
        ("h5p/", ".html"),
        ("", "service-worker.js"),
        ("", ".pdf"),
        ("", ".docx"),
    ]:
        matches = [n for n in assets if n.startswith(prefix) and n.endswith(suffix)]
        if matches:
            selected.add(matches[0])
    for name in assets if full else sorted(selected):
        with read(name) as stream:
            if digest(stream) != assets[name]:
                raise ValueError("Different live bytes for " + name)
    return dict(
        revision=sha, pages=data["pages"], verified=len(assets if full else selected)
    )


if __name__ == "__main__":
    task, target, sha, ref = sys.argv[1:]
    if task == "write":
        write(Path(target), sha, ref, json.loads(Path("package-lock.json").read_text()))
    elif task == "verify":
        for attempt in range(6):
            try:
                print(verify(target, sha, ref))
                break
            except (ValueError, KeyError, OSError):
                if attempt == 5:
                    raise
                time.sleep(15)
    else:
        sys.exit("Unknown task")
