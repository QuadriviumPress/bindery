"""Combine contract checks and cross-book differences without running book code."""
import argparse
import json
from lib.myst_duplication import inventory, purpose
from myst_drift import HOME, collect, contract, targets


def disposition(line):
    return purpose(line) or "review"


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
              "0 |")
    print("\n## Cross-book differences\n")
    for item in findings:
        print(f"- {item['action'][0].upper() + item['action'][1:]} — {item['finding'].replace('|', ' / ')}")


if __name__ == "__main__":
    main()
