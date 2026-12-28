"""Upgrade only installed shared packages, preserving book-specific dependencies."""
import json
import subprocess

from .myst_package import MEDIA, MEDIA_VERSION, PACKAGE, package_status
from .myst_sync import upgrade


def releases(base):
    return {PACKAGE: base["toolsVersion"], MEDIA: MEDIA_VERSION}


def registry(name, version):
    spec = f"{name}@{version}"
    data = json.loads(subprocess.check_output(
        ["npm", "view", spec, "version", "dist.integrity", "--json",
         "--registry=https://registry.npmjs.org", "--fetch-retries=1"], timeout=60))
    if data["version"] != version or not data["dist.integrity"].startswith("sha512-"):
        raise ValueError(f"Cannot verify {spec}")
    return data["dist.integrity"]


def rollout(root, names, base, write_plan=False):
    updates = {}
    integrity = {}
    pending = 0
    for name in names:
        book = root / name
        old = {path: (book / path).read_bytes() for path in ("package.json", "package-lock.json")}
        pkg = json.loads(old["package.json"])
        lock = json.loads(old["package-lock.json"])["packages"]
        pins = {}
        for key, version in releases(base).items():
            if key == MEDIA and key not in pkg["devDependencies"]:
                continue
            if package_status(pkg, lock, key, version):
                pins[key] = version
        print(name, ", ".join(f"{k} {pkg['devDependencies'][k]} -> {v}" for k, v in pins.items()) or "current")
        pending += bool(pins)
        if not write_plan or not pins:
            continue
        for key, version in pins.items():
            if key not in integrity:
                integrity[key] = registry(key, version)
        new = upgrade(old, pins, {})
        packages = json.loads(new["package-lock.json"])["packages"]
        for key, version in pins.items():
            if package_status(json.loads(new["package.json"]), packages, key, version):
                raise ValueError(f"{name}: npm did not upgrade {key}")
            if packages["node_modules/" + key]["integrity"] != integrity[key]:
                raise ValueError(f"{name}: registry integrity mismatch for {key}")
        updates.update({(book, path): (old[path], new[path]) for path in old})
    print(f"{pending} of {len(names)} repositories need updates.")
    return updates, pending
