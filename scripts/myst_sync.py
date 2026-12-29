"""Inspect or apply reviewed MyST migrations across local catalog checkouts."""
import argparse
from pathlib import Path
import subprocess
import sys

from lib.myst_rollout import rollout
from lib.myst_sync import apply, plan, preview
from myst_drift import HOME, ci_report, collect, contract, targets


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["media", "duplication", "exceptions", "status", "diff", "sync", "verify", "upgrade", "rollout-status"])
    parser.add_argument("--root", type=Path, default=HOME.parent)
    parser.add_argument("--book", help="Limit changes to one catalog entry")
    parser.add_argument("--dry-run", action="store_true", help="Preview sync or upgrade without writing")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--canary", action="store_true")
    group.add_argument("--all", action="store_true")
    parser.add_argument("--base", help="Git revision to compare exception counts with")
    args = parser.parse_args()
    if (args.canary or args.all) and (args.action != "upgrade" or args.book):
        parser.error("Choose one upgrade scope")
    if args.action == "upgrade" and not (args.dry_run or args.book or args.canary or args.all):
        parser.error("Specify --dry-run, --book, --canary or --all")
    if args.dry_run and args.action not in ("sync", "upgrade", "media"):
        parser.error("--dry-run applies to sync, media or upgrade")
    if args.base and args.action != "exceptions":
        parser.error("--base applies to exceptions")
    base, profiles = contract()
    if args.action == "exceptions":
        from lib import myst_exceptions
        if args.book and args.book not in profiles:
            parser.error("Unknown book")
        try:
            before = myst_exceptions.at_revision(args.base) if args.base else None
        except subprocess.CalledProcessError:
            parser.error(f"No MyST contract at revision {args.base}")
        # Without checkouts the report covers the contract alone.
        root = args.root.resolve() if (args.root / base["template"]).is_dir() or args.root != HOME.parent else None
        return myst_exceptions.report(base, profiles, before, root, args.book)
    profiles = targets(base, profiles)
    if args.book and args.book not in profiles:
        parser.error("Unknown book")
    root = args.root.resolve()
    if args.action == "media":
        from lib.myst_media import media_plan
        updates = {}
        for name, profile in profiles.items():
            if profile.get("media") and (not args.book or args.book == name):
                updates.update(media_plan(root / name, profile, base))
        if args.dry_run:
            print(preview(updates), end="")
        else:
            apply(updates)
            print(f"Updated {len(updates)} media configuration files.")
        return 0
    if args.action == "duplication":
        from lib.myst_duplication import inventory
        selected = {args.book: profiles[args.book]} if args.book else profiles
        print(f"Surveyed {len(selected)} MyST repositories")
        for finding in inventory(root, selected):
            print(finding)
        return 0
    reference = root / base["template"]
    if args.canary:
        profiles = {k: v for k, v in profiles.items() if k == reference.name or v.get("canary")}
    rows = collect(reference, base, profiles, args.book)
    if args.action in ("upgrade", "rollout-status"):
        if any(row["errors"] or row["changes"] for row in rows):
            ci_report(rows, base["version"])
            return 1
        try:
            names = [args.book] if args.book else list(profiles)
            updates, pending = rollout(root, names, base, args.action == "upgrade")
            if args.action == "rollout-status":
                return int(bool(pending))
            if args.dry_run:
                print(preview(updates), end="")
                return 0
            apply(updates)
            return ci_report(collect(reference, base, profiles, args.book), base["version"])
        except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
            parser.error(str(exc))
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
