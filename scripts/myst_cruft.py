"""Inventory MyST inputs without executing book code or changing repositories."""
import argparse
import collections
import csv
import hashlib
from lib.myst_media import assets, styles, START, END, REVIEW_START, REVIEW_END
from lib.myst_infrastructure import derive, render, DEPENDABOT, WORKFLOWS
import json
import os
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote

HOME = Path(__file__).resolve().parents[1]
CONFIG = HOME / "config/myst"


def books():
    base = json.loads((CONFIG / "baseline.json").read_text())
    return sorted([base["template"], *json.loads((CONFIG / "profiles.json").read_text())])


def git(repo, *args):
    return subprocess.check_output(["git", "-C", repo, *args])


def committed(repo, revision):
    tree = git(repo, "ls-tree", "-rz", revision)
    with subprocess.Popen(["git", "-C", repo, "cat-file", "--batch"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as proc:
        for entry in filter(None, tree.split(b"\0")):
            meta, path = entry.decode().split("\t", 1)
            mode, kind, oid = meta.split()
            data = b""
            if kind == "blob":
                proc.stdin.write(oid.encode() + b"\n")
                proc.stdin.flush()
                header = proc.stdout.readline().split()
                if header[:2] != [oid.encode(), b"blob"]:
                    raise ValueError(header)
                data = proc.stdout.read(int(header[2]))
                if len(data) != int(header[2]) or proc.stdout.read(1) != b"\n":
                    raise EOFError(path)
            yield path, mode, oid, data
        proc.stdin.close()
        proc.stdout.close()
        if proc.wait():
            raise RuntimeError(repo)


def working(repo):
    entries = git(repo, "ls-files", "-z", "--stage", "--others", "--exclude-standard")
    for entry in filter(None, entries.split(b"\0")):
        match = re.fullmatch(rb"(\d{6}) ([a-f0-9]+) (\d)\t(.*)", entry, re.S)
        path = (match[4] if match else entry).decode()
        f = repo / path
        if match and match[3] != b"0":
            raise ValueError(f"Unmerged path {f}")
        if match and match[1] == b"160000":
            yield path, "160000", match[2].decode(), b""
        elif f.is_symlink():
            yield path, "120000", "", os.readlink(f).encode()
        elif f.is_file():
            yield path, "100755" if f.stat().st_mode & 0o111 else "100644", "", f.read_bytes()


def scan(repo, revision):
    rows, mentions = [], collections.defaultdict(set)
    source = committed(repo, revision) if revision else working(repo)
    for path, mode, oid, data in source:
        kind = "commit" if mode == "160000" else "blob"
        if Path(path).suffix.lower() in {
            ".md", ".yml", ".yaml", ".json", ".js", ".ts", ".mjs", ".cjs",
            ".html", ".css", ".py", ".sh", ".svg", ".ipynb", ".tex", ".xml"
        } and not path.startswith(("source/", "h5p/libraries/")):
            text = unquote(data.decode(errors="replace"))
            for token in re.findall(r"(?<![\w.@+-])[\w.@+-]+(?:\(\d+\))?\.[a-zA-Z0-9]{1,10}\b", text):
                mentions[token].add(path)
            if path.endswith(".py"):
                for name in re.findall(r"""\bsave\(fig,\s*['"]([\w-]+)['"]""", text):
                    mentions[name + ".svg"].add(path)
            for ids in re.findall(r"\{(?:animation|audio)\}[ \t]+([\w, \t-]+)$", text, re.M):
                for media_id in ids.split(","):
                    mentions[media_id.strip() + ".svg"].add(path)
        rows.append(dict(book=repo.name, revision=revision, path=path, mode=mode,
                         object=oid, bytes=len(data),
                         sha256=hashlib.sha256(data).hexdigest() if kind == "blob" else ""))
    paths = {row["path"] for row in rows}
    for row in rows:
        path = row["path"]
        image = Path(path)
        row["print_for"] = ""
        if image.suffix.lower() in {".jpg", ".jpeg"}:
            web = image.with_suffix(".avif")
            if str(web) in paths and mentions[web.name] - {str(web)}:
                row["print_for"] = str(web)
        refs = sorted(mentions[Path(path).name] - {path})
        row.update(mentions=len(refs), example=refs[0] if refs else "")
    return rows


def classify(row):
    p = row["path"]
    if row["mode"] == "160000":
        return "KEEP", "pinned submodule, separate recovery required"
    if p.startswith("h5p/libraries/") and row["books"] > 1:
        return "SHARE", "identical H5P library input across books"
    if re.match(r"h5p/content/ch\d+-chapter-review/", p) and row["book"] in (
            "physicsOfMusic", "modernPhysics"):
        return "GENERATE", "chapter review, verify with h5p:check before migration"
    if p.startswith("reviews/") or p.endswith("CONVERSION_PLAN.md"):
        return "ARCHIVE", "historical record, check open findings and links"
    if p.startswith(("source/", "tex/", "schmidt-jones-sources/", "scripts/audio/sources/")):
        return "KEEP", "source or conversion evidence"
    if p.startswith("assets/graphics/"):
        if p.lower().endswith((".ai", ".ly", ".sib", ".mxl", ".musicxml", ".pages")) or ".pages/" in p.lower():
            return "KEEP", "editable artwork, notation or Pages document"
        if p.startswith("assets/graphics/form/XML/") and p.endswith(".xml"):
            return "KEEP", "MusicXML notation source"
    if p.startswith(("doc/", "docs/")) or "AUDIT" in p or p == "QA-REPORT.md":
        return "REVIEW", "check publication, currency and unique guidance"
    if Path(p).name == "ATTRIBUTIONS.md":
        return "KEEP", "asset attribution ledger"
    if p == "images/simulation-placeholder.png":
        return "KEEP", "default simulation fallback"
    if row.get("print_for"):
        return "KEEP", "JPEG original used for print"
    if p.startswith(("images/", "img/", "assets/", "icons/")) and not row["mentions"]:
        return "REVIEW", "no literal filename detected, check dynamic uses and attribution"
    if p.startswith(("scripts/", "plugins/", "css/", "pwa/", ".github/", "templates/")):
        if row["books"] > 1:
            return "REVIEW", "identical infrastructure, check Bindery ownership first"
        return "KEEP", "book tooling or presentation"
    if p.startswith(("chapters/", "content/", "front/", "back/", "appendices/", "experiments/")):
        return "KEEP", "edition content"
    if p.startswith(("tests/", "visual-style/")):
        return "KEEP", "tests and visual references"
    if p.startswith(("images/", "img/", "assets/", "icons/")):
        return "KEEP", "asset with literal filename reference"
    if p.startswith(("animations/", "audio/", "notation/", "h5p/")):
        return "KEEP", "interactive or media input"
    if p.startswith(("LICENSE", "SOURCES", "image-credits", "figure-replacements")):
        return "KEEP", "license or attribution ledger"
    if p.endswith((".md", ".ipynb")):
        return "KEEP", "text or notebook"
    return "KEEP", "configuration or other retained input"


def managed_hashes(root):
    """Only suppress exact matches to current Bindery sources."""
    base = json.loads((CONFIG / "baseline.json").read_text())
    profiles = json.loads((CONFIG / "profiles.json").read_text())
    template = base["template"]
    profiles[template] = {"capabilities": []}
    result = {}
    for name, profile in profiles.items():
        derive(profile)
        for path, source in assets(profile).items():
            result[name, path] = hashlib.sha256(source.read_bytes()).hexdigest()
        for path in [DEPENDABOT, *WORKFLOWS]:
            text = (root / template / path).read_text()
            if hashlib.sha256(text.encode()).hexdigest() == base["files"][path]["sha256"]:
                result[name, path] = hashlib.sha256(render(path, text, profile).encode()).hexdigest()
        css = (HOME / "packages/myst-tools/reading.css").read_text().rstrip()
        if profile.get("media"):
            css += f"\n\n{START}\n{END}"
        css += f"\n\n{REVIEW_START}\n{REVIEW_END}\n"
        result[name, "css/custom.css"] = hashlib.sha256(styles(profile, css).encode()).hexdigest()
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, nargs="?", help="Directory for detailed reports")
    parser.add_argument("--root", type=Path, default=HOME.parent)
    parser.add_argument("--ref", help="Inspect a Git revision instead of the working files")
    args = parser.parse_args()
    rows = []
    for name in books():
        repo = args.root / name
        revision = git(repo, "rev-parse", "--verify", "--end-of-options",
                       args.ref + "^{commit}").decode().strip() if args.ref else None
        rows.extend(scan(repo, revision))
    groups = collections.defaultdict(list)
    for row in rows:
        if row["sha256"]:
            groups[row["sha256"]].append(row)
    for group in groups.values():
        count = len({item["book"] for item in group})
        for row in group:
            row.update(copies=len(group), books=count)
    managed = managed_hashes(args.root)
    for row in rows:
        if not row["sha256"]:
            row.update(copies=1, books=1)
        row["action"], row["reason"] = classify(row)
        if row["sha256"] == managed.get((row["book"], row["path"])):
            row.update(action="KEEP", reason="matches Bindery-managed source")
    print(f"{len(rows)} entries in {len(books())} repositories, {sum(r['bytes'] for r in rows):,} bytes")
    for action, count in sorted(collections.Counter(r['action'] for r in rows).items()):
        print(f"{action:10} {count:6}")
    if not args.output:
        return
    args.output.mkdir(parents=True, exist_ok=True)
    for name, selected in (("inventory", rows), ("candidates", [r for r in rows if r["action"] != "KEEP"])):
        with (args.output / (name + ".csv")).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(selected)
    duplicates = [dict(sha256=k, bytes=v[0]["bytes"], extra_bytes=(len(v)-1)*v[0]["bytes"],
                       paths=[r["book"] + "/" + r["path"] for r in v])
                  for k, v in groups.items() if len(v) > 1]
    duplicates.sort(key=lambda r: -r["extra_bytes"])
    (args.output / "duplicates.json").write_text(json.dumps(duplicates, indent=2) + "\n")


if __name__ == "__main__":
    main()
