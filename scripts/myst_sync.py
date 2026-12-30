"""Inspect or apply reviewed MyST migrations across local catalog checkouts."""
import argparse
from pathlib import Path
import subprocess
import sys

from lib import myst_migration, myst_preservation
from lib.myst_duplication import REVIEWED, inventory, purpose
from lib.myst_functions import FunctionScan
from lib.myst_rollout import rollout
from lib.myst_sync import apply, plan, preview
from myst_drift import HOME, ci_report, collect, contract, targets


def fleet_audit(root, base, profiles, rows):
    """Summarize conformance, upgrades and open migrations across the fleet."""
    failed = ci_report(rows, base["version"])
    pending, problems = myst_migration.status(base, root, rows)
    problems.extend(myst_preservation.audit(root, profiles))
    try:
        print("## MyST fleet audit\n")
        print("```")
        _, stale = rollout(root, list(profiles), base)
        print("```\n")
    except (OSError, ValueError, KeyError) as exc:
        print("```\n")
        stale = 0
        problems.append(str(exc))
    print(f"{sum(not (r['errors'] or r['changes']) for r in rows)} of {len(rows)} repositories conform. "
          f"{stale} need package updates.\n")
    for release, deadline in (("migration", "deadline"), ("transition", "reviewDate")):
        if release in base:
            late = myst_migration.overdue({"deadline": base[release][deadline]})
            print(f"Open {release} until {base[release][deadline]} ({base[release]['owner']}).\n")
            if release == "transition" and (late or not any(r.get("transition") for r in rows)):
                problems.append("Close the expired or completed transition in baseline.json")
    if pending:
        print("Pending migration: " + ", ".join(pending) + "\n")
    scan = FunctionScan()
    survey = list(inventory(root, profiles, scan))
    problems.extend(scan.errors + scan.regressions)
    findings = [line for line in survey if not purpose(line) and line not in problems]
    if not scan.errors:
        findings.extend(f"Retire stale function baseline {key[:12]} from config/myst/duplicate-functions.json"
                        for key in sorted(scan.stale))
    used = {line.split(" ")[1].rstrip(":") for line in survey if line.startswith("Variants ")}
    findings += [f"Remove stale entry {path} from config/myst/adapters.json" for path in sorted(REVIEWED.keys() - used)]
    for label, items in (("Fix", problems), ("Review", findings)):
        if items:
            print(f"### {label}\n")
            print("\n".join(f"- {item}" for item in items) + "\n")
    return int(bool(failed or problems or (stale and "migration" not in base)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["media", "duplication", "exceptions", "status", "diff", "sync", "verify", "audit", "upgrade", "rollout-status"])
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
    if args.book and args.action == "audit":
        parser.error("audit covers the whole fleet")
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
        return myst_exceptions.report(profiles, before, root, args.book)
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
        selected = {args.book: profiles[args.book]} if args.book else profiles
        print(f"Surveyed {len(selected)} MyST repositories")
        scan = FunctionScan()
        for finding in inventory(root, selected, scan):
            reason = purpose(finding)
            if finding in scan.errors:
                print(f"Error {finding}")
            elif finding in scan.regressions:
                print(f"Review NEW {finding}")
            else:
                print(f"Classified {finding} ({reason})" if reason else f"Review {finding}")
        if len(selected) > 1:
            print(f"{len(scan.regressions)} new duplicate function groups, {len(scan.errors)} scan errors.")
        return int(bool(scan.errors))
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
    if args.action == "audit":
        return fleet_audit(root, base, profiles, rows)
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
