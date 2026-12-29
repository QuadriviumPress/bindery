"""Canonical package, book adapters and composable MyST requirements."""
import hashlib
import json
from pathlib import Path
import re

HOME = Path(__file__).resolve().parents[2]
SOURCE = HOME / "packages/myst-tools"
PACKAGE = "@quadriviumpress/myst-tools"
MEDIA = "@quadriviumpress/myst-media"
MEDIA_VERSION = json.loads((HOME / "packages/myst-media/package.json").read_text())["version"]
META = json.loads((SOURCE / "package.json").read_text())
READING_HISTORY = json.loads((SOURCE / "reading-history.json").read_text())
RULES = json.loads((SOURCE / "capabilities.json").read_text())
RULES["keyboard"] = {"files": ["scripts/keyboard.mjs"]}


def verify_package(base):
    if META["name"] != PACKAGE or META["version"] != base["toolsVersion"]:
        raise ValueError("MyST tools package name or version mismatch")
    if hashlib.sha256((SOURCE / "reading.css").read_bytes()).hexdigest() in READING_HISTORY:
        raise ValueError("reading-history.json lists earlier releases only")


def package_status(pkg, lock, name=PACKAGE, current=None):
    """Return a review note for a supported older release, or None when current."""
    current = current or META["version"]
    spec = pkg.get("devDependencies", {}).get(name)
    entry = lock.get("node_modules/" + name, {})
    if lock[""].get("devDependencies", {}).get(name) != spec:
        raise ValueError(f"{name} dependency differs from the lockfile")
    if not re.fullmatch(r"\d+\.\d+\.\d+", spec or ""):
        raise ValueError(f"{name} needs an exact published version, found {spec!r}")
    url = f"https://registry.npmjs.org/{name}/-/{name.split('/')[1]}-{spec}.tgz"
    if (entry.get("version") != spec or entry.get("resolved") != url
            or not entry.get("integrity", "").startswith("sha512-")):
        raise ValueError(f"{name} lockfile entry does not match the published release")
    used, latest = (tuple(map(int, v.split("."))) for v in (spec, current))
    if used > latest or used[0] != latest[0]:
        raise ValueError(f"{name} {spec} is not supported by release {current}")
    return f"Update {name} from {spec} to {current}" if used < latest else None


def requirements(book, profile, pkg):
    errors = []
    dev = pkg.get("devDependencies", {})
    scripts = pkg["scripts"]
    # A valid older lock may still lack the backend selected by this book.
    typst = profile.get("workflows", {}).get("deploy", {}).get("setup-typst")
    notebook = "execution" in profile["capabilities"] and "exports" in profile
    for needed, package, minimum in (
        (typst or notebook, PACKAGE, "2.9.0"),
        ("audio" in profile.get("media", []), MEDIA, "1.4.0"),
    ):
        if needed and tuple(map(int, dev.get(package, "0").split("."))) < tuple(map(int, minimum.split("."))):
            errors.append(f"Selected backend requires {package} >= {minimum}")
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
