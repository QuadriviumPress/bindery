"""Canonical package, book adapters and composable MyST requirements."""
from base64 import b64encode
import hashlib
import json
from pathlib import Path
import re

HOME = Path(__file__).resolve().parents[2]
SOURCE = HOME / "packages/myst-tools"
# Books that have not moved to the published package keep a reviewed local archive.
VENDOR = "vendor/myst-tools.tgz"
SPEC = "file:" + VENDOR
PACKAGE = "@quadriviumpress/myst-tools"
META = json.loads((SOURCE / "package.json").read_text())
READING_HISTORY = json.loads((SOURCE / "reading-history.json").read_text())
RULES = json.loads((SOURCE / "capabilities.json").read_text())


def integrity(data):
    return "sha512-" + b64encode(hashlib.sha512(data).digest()).decode()


def verify_package(base):
    if META["name"] != PACKAGE or META["version"] != base["toolsVersion"]:
        raise ValueError("MyST tools package name or version mismatch")
    if hashlib.sha256((SOURCE / "reading.css").read_bytes()).hexdigest() in READING_HISTORY:
        raise ValueError("reading-history.json lists earlier releases only")


def package_status(book, pkg, lock, vendored):
    """Return a review note for a supported older release, or None when current."""
    spec = pkg.get("devDependencies", {}).get(PACKAGE)
    entry = lock.get("node_modules/" + PACKAGE, {})
    if lock[""].get("devDependencies", {}).get(PACKAGE) != spec:
        raise ValueError("MyST tools dependency differs from the lockfile")
    if spec == SPEC:
        archive = (book / VENDOR).read_bytes()
        if entry.get("resolved") != SPEC or entry.get("integrity") != integrity(archive):
            raise ValueError("MyST tools lockfile differs from the local archive")
        if hashlib.sha256(archive).hexdigest() not in vendored:
            raise ValueError(f"Unrecognized {VENDOR}")
        return f"Replace {VENDOR} with the published {PACKAGE} {META['version']}"
    if not re.fullmatch(r"\d+\.\d+\.\d+", spec or ""):
        raise ValueError(f"{PACKAGE} needs an exact published version, found {spec!r}")
    url = f"https://registry.npmjs.org/{PACKAGE}/-/myst-tools-{spec}.tgz"
    if (entry.get("version") != spec or entry.get("resolved") != url
            or not entry.get("integrity", "").startswith("sha512-")):
        raise ValueError("MyST tools lockfile does not match the published release")
    used, current = (tuple(map(int, v.split("."))) for v in (spec, META["version"]))
    if used > current or used[0] != current[0]:
        raise ValueError(f"{PACKAGE} {spec} is not supported by release {META['version']}")
    return f"Update {PACKAGE} from {spec} to {META['version']}" if used < current else None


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
