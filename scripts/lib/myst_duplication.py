"""Classification and advisory inventory of repeated infrastructure in catalog checkouts."""
from collections import defaultdict
import json
from pathlib import Path
import re
import subprocess

import yaml

from .myst_media import assets
from .myst_functions import FunctionScan


def inventory(root, profiles, scan=None):
    scan = scan or FunctionScan()
    groups, versions, variants = (defaultdict(lambda: defaultdict(list)) for _ in range(3))
    shared = Path(__file__).resolve().parents[2] / "packages"
    utilities = {p.name for p in shared.glob("myst-*/*") if p.suffix in (".mjs", ".py", ".sh")}
    for name, profile in profiles.items():
        book = root / name
        pkg = json.loads((book / "package.json").read_text())
        managed = assets(profile)
        aliases = {name, pkg["name"], profile.get("exports", {}).get("name", name)}
        pattern = re.compile("|".join(map(re.escape, sorted(aliases, key=len, reverse=True))))
        for key, value in pkg.get("devDependencies", {}).items():
            versions[key][value].append(name)
        paths = subprocess.check_output(["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z", "--", "scripts", ".github/workflows",
                                         "requirements*.txt"], cwd=book, text=True)
        for path in filter(None, paths.split("\0")):
            file = book / path
            if not file.is_file() or file.is_symlink() or file.suffix not in (".py", ".sh", ".mjs", ".js", ".cjs", ".yml", ".txt"):
                continue
            if path in managed and file.read_bytes() == managed[path].read_bytes():
                continue  # Already compared byte-for-byte by the drift audit.
            source = file.read_text()
            if path.startswith("scripts/"):
                scan.add(f"{name}/{path}", source)
            if path.startswith("requirements"):
                for key, pin in re.findall(r"(?m)^([\w.-]+)(?:==| @ )([^\n]+)", source):
                    versions["pip/" + key.lower()][pin].append(name)
            elif path.startswith(".github/"):
                for job in yaml.safe_load(source)["jobs"].values():
                    if "steps" in job:
                        steps = json.dumps(job["steps"], sort_keys=True)
                        groups["job steps"][pattern.sub("BOOK", steps)].append(f"{name}/{path}")
            elif len(source.splitlines()) >= 12:
                label = f"{name}/{path}"
                groups["script"][pattern.sub("BOOK", source)].append(label)
                variants[path][pattern.sub("BOOK", source)].append(name)
                if file.name in utilities:
                    yield f"Shared utility candidate: {label}"
    yield from scan.findings()
    for kind, items in groups.items():
        for files in items.values():
            if len({f.split('/')[0] for f in files}) > 1:
                yield f"Repeated {kind}: " + ", ".join(files)
    for key, pins in sorted(versions.items()):
        if len(pins) > 1:
            yield f"Versions {key}: " + " | ".join(f"{pin} ({', '.join(names)})" for pin, names in pins.items())
    for path, copies in sorted(variants.items()):
        if len(copies) > 1:
            yield f"Variants {path}: " + " | ".join(", ".join(names) for names in copies.values())


REVIEWED = json.loads((Path(__file__).resolve().parents[2] / "config/myst/adapters.json").read_text())


def purpose(finding, reviewed=REVIEWED):
    """Return the documented purpose of a same-path variant, or None when it needs review."""
    match = re.fullmatch(r"Variants (\S+): (.*)", finding)
    if not match or match[1] not in reviewed:
        return None
    entry = reviewed[match[1]]
    books = {name.strip() for name in re.split(r"[|,]", match[2])}
    return entry["purpose"] if books <= set(entry["books"]) else None
