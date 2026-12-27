"""Canonical package, book adapters and composable MyST requirements."""
from base64 import b64encode
import hashlib
import json
from pathlib import Path
import tarfile

HOME = Path(__file__).resolve().parents[2]
SOURCE = HOME / "packages/myst-tools"
ARCHIVE = HOME / "config/myst/myst-tools.tgz"
VENDOR = "vendor/myst-tools.tgz"
SPEC = "file:" + VENDOR
PACKAGE = "@quadriviumpress/myst-tools"
META = json.loads((SOURCE / "package.json").read_text())
RULES = json.loads((SOURCE / "capabilities.json").read_text())


def integrity(data):
    return "sha512-" + b64encode(hashlib.sha512(data).digest()).decode()


def verify_package(base):
    if META["name"] != PACKAGE or META["version"] != base["toolsVersion"]:
        raise ValueError("MyST tools package name or version mismatch")
    sources = {"package/" + p.relative_to(SOURCE).as_posix(): p.read_bytes()
               for p in SOURCE.rglob("*") if p.is_file() and "node_modules" not in p.parts}
    with tarfile.open(ARCHIVE, "r:gz") as archive:
        for entry in archive:
            if not entry.isfile() or sources.pop(entry.name, None) != archive.extractfile(entry).read():
                raise ValueError(f"Unexpected or stale package member: {entry.name}")
    if sources:
        raise ValueError(f"Missing package members: {list(sources)}")


def package_status(book, pkg, lock, previous):
    entry = lock.get("node_modules/" + PACKAGE, {})
    archive = (book / VENDOR).read_bytes()
    if (pkg.get("devDependencies", {}).get(PACKAGE) != SPEC
            or lock[""].get("devDependencies", {}).get(PACKAGE) != SPEC
            or entry.get("resolved") != SPEC or entry.get("integrity") != integrity(archive)):
        raise ValueError("MyST tools dependency or lockfile differs from the local archive")
    if archive == ARCHIVE.read_bytes() and entry.get("version") == META["version"]:
        return "match"
    if hashlib.sha256(archive).hexdigest() in previous and entry.get("version") != META["version"]:
        return "migration"
    raise ValueError(f"Unrecognized {VENDOR} or incorrect locked version")


def requirements(book, profile, pkg):
    errors = []
    dev = pkg.get("devDependencies", {})
    scripts = pkg["scripts"]
    for name in ["standard", *profile["capabilities"]]:
        rules = RULES[name]
        checks = {
            "dependencies": lambda key: key in dev,
            "scripts": lambda key: bool(scripts.get(key, "").strip()),
            "files": lambda key: (book / key).is_file(),
            "directories": lambda key: (book / key).is_dir(),
        }
        for kind, exists in checks.items():
            for option in rules.get(kind, []):
                if not any(exists(key) for key in option.split("|")):
                    errors.append(f"{name} requires {kind} {option}")
        for script, steps in rules.get("steps", {}).items():
            for step in steps:
                if step not in scripts.get(script, "").split(" && "):
                    errors.append(f"{name} requires {step} in {script}")
        for script, flag in rules.get("flags", {}).items():
            if flag not in scripts.get(script, "").split():
                errors.append(f"{name} requires {flag} in {script}")
        for kind, inputs in rules.get("workflow", {}).items():
            for key, value in inputs.items():
                if profile.get("workflows", {}).get(kind, {}).get(key) != value:
                    errors.append(f"{name} requires {kind} input {key}={value}")
    return errors
