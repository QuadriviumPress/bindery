"""One bounded migration lets listed repositories keep a reviewed older state."""
from datetime import date, timedelta
import json
import re

from .myst_package import MEDIA, MEDIA_VERSION, PACKAGE

HORIZON = timedelta(days=90)


def allowances(base):
    """List the baseline entries that accept an older implementation."""
    found = [key for key in ("previousPins", "previousToolchains") if base.get(key)]
    if any(spec.get("previous") for spec in base["files"].values()):
        found.append("files.*.previous")
    return found


def release(version):
    return tuple(map(int, version.split(".")))


def within(step, version):
    """Accept any exact release from the oldest allowed one up to the target."""
    return bool(re.fullmatch(r"\d+\.\d+\.\d+", version or "")) and \
        release(step["from"]) <= release(version) < release(step["to"])


def validate(base, names):
    """Reject unbounded or obsolete allowances. Independent of today's date."""
    migration = base.get("migration")
    legacy = allowances(base)
    if not migration:
        return [f"baseline: {key} needs an open migration or transition" for key in legacy
                if "transition" not in base]
    errors = []
    date.fromisoformat(migration["deadline"])
    if migration["target"] != base["version"]:
        errors.append(f"migration targets {migration['target']} but the baseline is {base['version']}")
    if unknown := set(migration["repositories"]) - set(names):
        errors.append(f"migration lists unknown repositories {sorted(unknown)}")
    current = {PACKAGE: base["toolsVersion"], MEDIA: MEDIA_VERSION}
    for name, step in migration.get("packages", {}).items():
        if step["to"] != current[name]:
            errors.append(f"migration target for {name} is {step['to']}, expected {current[name]}")
        old, new = release(step["from"]), release(step["to"])
        if old >= new or old[0] != new[0]:
            errors.append(f"migration for {name} must start from an earlier release of the same major")
    if not legacy and not migration.get("packages"):
        errors.append("migration allows nothing. Remove it from baseline.json")
    return [f"baseline: {error}" for error in errors]


def covering(base, book):
    migration = base.get("migration")
    return migration if migration and book in migration["repositories"] else None


def overdue(migration, today=None):
    return (today or date.today()) > date.fromisoformat(migration["deadline"])


def package_errors(base, book, dev, notes, errors, review, today=None):
    """Older shared releases pass only inside an open migration."""
    migration = covering(base, book)
    for name, note in notes.items():
        step = (migration or {}).get("packages", {}).get(name)
        if not step or not within(step, dev.get(name)):
            errors.append(f"{note}. Shared packages must match the baseline release")
        elif overdue(migration, today):
            errors.append(f"{note}. Migration deadline {migration['deadline']} passed ({migration['owner']})")
        else:
            review.append(f"{note} by {migration['deadline']} ({migration['owner']})")


def accepts_earlier_styles(base, book, today=None):
    migration = covering(base, book)
    return bool(migration and PACKAGE in migration.get("packages", {}) and not overdue(migration, today))


def status(base, root, rows, today=None):
    """Return (pending repositories, problems) for the fleet audit."""
    migration = base.get("migration")
    if not migration:
        return [], []
    changed = {row["book"] for row in rows if row.get("changes") or row.get("transition")}
    steps = migration.get("packages", {})
    pending, problems = [], []
    for book in migration["repositories"]:
        dev = json.loads((root / book / "package.json").read_text()).get("devDependencies", {})
        stale = any(dev.get(name, step["to"]) != step["to"] for name, step in steps.items())
        if stale or book in changed:
            pending.append(book)
    due = date.fromisoformat(migration["deadline"])
    today = today or date.today()
    if not pending:
        problems.append("Every listed repository has converged. Remove migration and its allowances from baseline.json")
    elif overdue(migration, today):
        problems.append(f"Migration deadline {due} passed ({migration['owner']})")
    if due - today > HORIZON:
        problems.append(f"Migration deadline {due} is more than {HORIZON.days} days away")
    return pending, problems
