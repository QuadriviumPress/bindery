"""Stage generated editions separately from author files."""

import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

KINDS = {
    "chapters": ["import:source", "import:cnx", "convert"],
    "figures": ["render:figures", "figures"],
    "quizzes": ["h5p:generate"],
    "notation": ["notation:render"],
    "media": ["h5p:prepare"],
    "audio": ["audio:render"],
    "exports": ["build:exports", "export"],
    "site": ["build"],
}


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def snapshot(root):
    return {
        str(p.relative_to(root)): digest(p)
        for p in sorted(root.rglob("*"))
        if p.is_file() and not p.is_symlink()
    }


def generate(book, scripts, a, run):
    kind = a.kind
    steps = [["npm", "run", s] for s in KINDS[kind] if s in scripts][:1]
    if not steps and kind == "chapters" and book.name == "energyAndHumanAmbitions":
        steps = [["sh", "scripts/build.sh"]]
    if not steps and kind == "figures":
        steps = [
            ["python3", str(p.relative_to(book))]
            for p in sorted((book / "scripts/figures").glob("*.py"))
            if p.name not in ("figstyle.py", "labstyle.py", "figure_output.py", "__init__.py")
        ]
    row = dict(book=book.name, kind=kind, steps=steps)
    if not steps:
        row["error" if a.book else "skipped"] = "No registered generator"
        return row
    if a.dry_run:
        return row
    listing = (
        subprocess.check_output(
            ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
            cwd=book,
        )
        .decode()
        .split("\0")
    )
    inputs = {}
    for name in sorted(set(listing) - {""}):
        p = book / name
        if p.is_symlink():
            raise ValueError("Cannot stage symbolic link " + name)
        if p.is_file():
            inputs[name] = digest(p)
    info = dict(
        inputs=inputs,
        steps=steps,
        node=subprocess.check_output(["node", "-v"], text=True).strip(),
        revision=subprocess.run(
            ["git", "rev-parse", "--verify", "--quiet", "HEAD"],
            cwd=book,
            text=True,
            capture_output=True,
        ).stdout.strip()
        or "uncommitted",
        python=subprocess.check_output(["python3", "--version"], text=True).strip(),
        npm=subprocess.check_output(["npm", "--version"], text=True).strip(),
        runner=digest(Path(__file__)),
    )
    key = hashlib.sha256(json.dumps(info, sort_keys=True).encode()).hexdigest()
    cache = Path.home() / ".cache/quire/generated" / book.name / kind
    cache.mkdir(parents=True, exist_ok=True)
    dest = cache / key
    manifest = dest / "manifest.json"
    if not a.force and manifest.exists():
        old = json.loads(manifest.read_text())
        if old["outputs"] == snapshot(dest / "output"):
            row.update(cached=True, manifest=str(manifest), changes=old["changes"])
    if not row.get("cached"):
        with tempfile.TemporaryDirectory(dir=cache) as tmp:
            work = Path(tmp) / book.name
            for name in inputs:
                (work / name).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(book / name, work / name)
            (work / "node_modules").symlink_to(
                book / "node_modules", target_is_directory=True
            )
            for step in steps:
                run(work, step, a)
            (work / "node_modules").unlink()
            after = snapshot(work)
            changes = sorted(
                n for n in set(inputs) | set(after) if inputs.get(n) != after.get(n)
            )
            stage = Path(tmp) / "edition"
            output = stage / "output"
            output.mkdir(parents=True)
            for n in changes:
                if n in after:
                    (output / n).parent.mkdir(parents=True, exist_ok=True)
                    shutil.copy2(work / n, output / n)
            info.update(changes=changes, outputs=snapshot(output))
            (stage / "manifest.json").write_text(json.dumps(info, indent=2))
            if dest.exists():
                shutil.rmtree(dest)
            stage.rename(dest)
            row.update(manifest=str(manifest), changes=changes, cached=False)
    if a.check:
        stale = [
            n
            for n in row["changes"]
            if n in inputs
            or not n.startswith(("_build/", ".generated/", "__pycache__/"))
            and not n.endswith(".pyc")
        ]
        if stale:
            row["error"] = "Generated files differ from checkout"
    return row
