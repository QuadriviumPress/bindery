"""Combine contract checks and cross-book differences without running book code."""
import argparse
import json
from lib.myst_duplication import inventory
from myst_drift import HOME, collect, contract, targets


def disposition(line):
    if line.startswith("Versions @quadriviumpress/"):
        return "upgrade shared packages"
    if line.startswith("Versions pip/pillow:"):
        return "verify renderer and header requirements"
    if not line.startswith("Variants "):
        return "review"
    name = line.split(":")[0].split("/")[-1]
    if name.startswith(("verify", "validate", "generate-h5p", "render-notation")):
        return "retain local questions, font settings and editorial checks on shared engines"
    if "figure" in name or name in ("brand_assets.py", "figstyle.py"):
        return "retain book artwork, palettes and replacement ledgers with shared renderer pins"
    if name in ("build_book.py", "config.py", "crawl_libretexts.py", "emit.py", "extract.py",
                "html_to_myst.py", "import_source.py", "layout.py", "mathtext.py",
                "resolve_references.py", "textutil.py"):
        return "retain source-specific layout, numbering and parsing rules"
    return "review"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    base, books = contract()
    profiles = targets(base, books)
    root = HOME.parent
    rows = collect(root / base["template"], base, profiles, None)
    findings = [{"finding": line, "action": disposition(line)} for line in inventory(root, profiles)]
    if args.json:
        print(json.dumps(dict(contract=base["version"], profiles=profiles, books=rows,
                              differences=findings), indent=2))
        return
    print("# MyST infrastructure inventory\n")
    print("Regenerate with `python3 scripts/myst_inventory.py`. Add `--json` for file fingerprints,"
          " commands, workflow inputs, profile settings and individual findings.\n")
    print("| Repository | Blocking | Migrations | Review | Exceptions |\n|---|---:|---:|---:|---:|")
    for row in rows:
        name = row["book"]
        print(f"| {name} | {len(row['errors'])} | {len(row['changes'])} | {len(row['review'])} | "
              f"{len(profiles[name].get('exceptions', {}))} |")
    print("\n## Cross-book differences\n")
    for item in findings:
        print(f"- {item['action'].capitalize()} — {item['finding'].replace('|', ' / ')}")


if __name__ == "__main__":
    main()
