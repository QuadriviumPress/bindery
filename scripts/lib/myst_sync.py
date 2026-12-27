"""Plan reviewed migrations in memory and validate the whole batch before writing."""
import difflib
import hashlib
import json
import os
from pathlib import Path
import subprocess
import tempfile

from .myst_package import ARCHIVE, PACKAGE, VENDOR, package_status
from .myst_infrastructure import DEPENDABOT, WORKFLOWS, render
from .myst_tools import TOOLS, render_tool


STYLE = "css/custom.css"
READING = Path(__file__).resolve().parents[2] / "packages/myst-tools" / "reading.css"
END_STYLE = b"/* End QuadriviumPress reading styles. */\n"


def sha(data):
    return hashlib.sha256(data).hexdigest()


def upgrade(old, pins, toolchain):
    package = json.loads(old["package.json"])
    package.update(toolchain)
    package["devDependencies"].update(pins)
    manifest = (json.dumps(package, indent=2, ensure_ascii=False) + "\n").encode()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        if PACKAGE in package["devDependencies"]:
            (root / VENDOR).parent.mkdir()
            (root / VENDOR).write_bytes(ARCHIVE.read_bytes())
        (root / "package.json").write_bytes(manifest)
        lockfile = root / "package-lock.json"
        if VENDOR in old:
            # npm otherwise reuses the previous integrity for the same file: URL.
            previous = json.loads(old["package-lock.json"])
            del previous["packages"]["node_modules/" + PACKAGE]
            lockfile.write_text(json.dumps(previous))
        else:
            lockfile.write_bytes(old["package-lock.json"])
        subprocess.run(["npm", "install", "--package-lock-only", "--ignore-scripts",
                        "--no-audit", "--no-fund", "--loglevel=error"], cwd=root, check=True,
                       stdout=subprocess.DEVNULL, timeout=180)
        lock = json.loads(lockfile.read_bytes())["packages"]
        if PACKAGE in package["devDependencies"]:
            package_status(root, package, lock, [])
        if toolchain and lock[""].get("engines") != toolchain["engines"]:
            raise ValueError("npm produced inconsistent engines")
        for key, pin in package["devDependencies"].items():
            if lock[""]["devDependencies"].get(key) != pin or (
                    key in pins and lock["node_modules/" + key]["version"] != pin):
                raise ValueError(f"npm produced an inconsistent lock for {key}")
        return {"package.json": manifest, "package-lock.json": lockfile.read_bytes()}


def plan(book, reference, result, base, profile):
    if not result["changes"] or result["errors"]:
        raise ValueError(f"{book.name} has no safe migration")
    old, new = {}, {}
    for name in result["changes"]:
        path = book / name
        if path.resolve() != path.absolute() or path.stat().st_nlink != 1:
            raise ValueError(f"Refusing linked file {path}")
        old[name] = path.read_bytes()
        record = result["files"][name]
        if sha(old[name]) != record["sha256"]:
            raise ValueError(f"Changed since audit: {path}")
        if name in ("package.json", "package-lock.json"):
            continue
        if name == VENDOR:
            new[name] = ARCHIVE.read_bytes()
            continue
        if name in (".nvmrc", ".node-version"):
            new[name] = (base["engines"]["node"].removeprefix(">=") + "\n").encode()
            continue
        if name == (profile or {}).get("stylesheet", STYLE):
            data = READING.read_bytes() + old[name].partition(END_STYLE)[2]
        elif name in WORKFLOWS or name == DEPENDABOT:
            data = render(name, (reference / name).read_text(), profile or {}).encode()
        elif name in TOOLS:
            data = render_tool(name, (reference / name).read_text(), base, profile).encode()
        elif base["files"][name]["ownership"] == "managed":
            data = (reference / name).read_bytes()
        else:
            raise ValueError(f"Not a managed path: {name}")
        if sha(data) != record["expected"]:
            raise ValueError(f"Reference changed since audit: {name}")
        new[name] = data
    if result["upgrades"] or result["toolchain"] or VENDOR in old:
        new.update(upgrade(old, result["upgrades"], result["toolchain"]))
    return {(book, name): (before, new[name]) for name, before in old.items()}


def preview(updates):
    lines = []
    for (book, name), (old, new) in updates.items():
        if name == VENDOR:
            lines.append(f"{book.name}/{name} SHA256 {sha(old)} -> {sha(new)}\n")
        else:
            lines.extend(difflib.unified_diff(old.decode().splitlines(True), new.decode().splitlines(True),
                                              f"a/{book.name}/{name}", f"b/{book.name}/{name}"))
    return "".join(lines)


def replace(path, data):
    # Stage alongside the target so failed writes cannot truncate the original.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as output:
        staged = Path(output.name)
        try:
            output.write(data)
            output.close()
            staged.chmod(path.stat().st_mode & 0o777)
            os.replace(staged, path)
        finally:
            staged.unlink(missing_ok=True)


def apply(updates):
    for book, name in updates:
        def git(*args):
            return subprocess.check_output(["git", "-C", str(book), *args], text=True).strip()
        path = book / name
        if Path(git("rev-parse", "--show-toplevel")) != book.resolve():
            raise ValueError(f"Not a repository root: {book}")
        if git("ls-files", "--", name) != name or git("status", "--porcelain", "--", name):
            raise ValueError(f"Refusing dirty or untracked {path}")
        if path.resolve() != path.absolute() or path.stat().st_nlink != 1 or path.read_bytes() != updates[book, name][0]:
            raise ValueError(f"Changed since audit: {path}")
    written = []
    try:
        for (book, name), (old, new) in updates.items():
            path = book / name
            if path.resolve() != path.absolute() or path.stat().st_nlink != 1 or path.read_bytes() != old:
                raise ValueError(f"Changed during sync: {path}")
            replace(path, new)
            written.append((path, old))
    except (OSError, ValueError, KeyboardInterrupt):
        for path, old in reversed(written):
            replace(path, old)
        raise
