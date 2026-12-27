"""Inspect or apply reviewed MyST migrations across local catalog checkouts."""
import argparse
from pathlib import Path
import subprocess
import sys

from lib.myst_sync import apply, plan, preview
from myst_drift import HOME, ci_report, collect, contract, targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["status", "diff", "sync", "verify"])
    parser.add_argument("--root", type=Path, default=HOME.parent)
    parser.add_argument("--book", help="Limit changes to one catalog entry")
    parser.add_argument("--dry-run", action="store_true", help="Preview sync without writing")
    args = parser.parse_args()
    if args.dry_run and args.action != "sync":
        parser.error("--dry-run applies to sync only")
    base, profiles = contract()
    profiles = targets(base, profiles)
    if args.book and args.book not in profiles:
        parser.error("Unknown book")
    root = args.root.resolve()
    reference = root / base["template"]
    rows = collect(reference, base, profiles, args.book)
    if args.action == "verify":
        return ci_report(rows, base["version"])
    if args.action == "status" or any(row["errors"] for row in rows):
        for row in rows:
            print(row["book"], " | ".join(row["errors"] + row["changes"] + row["review"]) or "OK")
        return int(any(row["errors"] or row["changes"] for row in rows))

    updates = {}
    try:
        for row in rows:
            name = row["book"]
            if row.get("transition") and not row["changes"]:
                print(f"{name}: {row['transition']} (manual navigation update)", file=sys.stderr)
            if row["changes"] and (not args.book or name == args.book):
                updates.update(plan(root / name, reference, row, base, profiles[name]))
        if args.action == "diff" or args.dry_run:
            print(preview(updates), end="")
            return 0
        apply(updates)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        parser.error(str(exc))
    print(f"Updated {len(updates)} files in {len({book for book, _ in updates})} repositories.")
    if updates:
        rows = collect(reference, base, profiles, args.book)
    return ci_report(rows, base["version"])


if __name__ == "__main__":
    raise SystemExit(main())
