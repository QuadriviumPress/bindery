"""Keep book exceptions explained, time-limited, necessary and countable."""
from collections import defaultdict
from datetime import date, timedelta
import json
import re
import subprocess

import yaml

from .myst_contract import commands
from .myst_infrastructure import WORKFLOWS
from .myst_media import configuration
from .myst_package import HOME

COMMANDS = ("start", "build", "check", "deploy")
# Settings that describe what a book needs. Every other profile setting is an exception.
CONFIGURATION = {"capabilities", "figureExtras", "smokeChapter", "themeColor", "quizGenerator", "sourceFormat", "pythonSources", "spelling", "memory", "printBackend",
                 "hiddenPages", "requiredAssets", "canary", "docxNavigation", "localStatic", "media",
                 "exports", "workflows"}
WORKAROUNDS = {"afterHtml", "localPlugins", "exceptions"}
INPUTS = {"node-options", "install-hunspell", "install-ipykernel", "setup-typst", "timeout-minutes"}
OVERRIDE_INPUTS = {"pre-build-command"}
# Verifier flags. A stricter check needs no approval. A relaxed one is an exception.
STRICTER = {"--print", "--no-unused-images"}
RELAXED = {"--allow-unused-footnotes"}
DEFAULTS = {"pip": False, "docxNavigation": False, "cacheVersion": "v1"}
NOTICE = timedelta(days=30)
HORIZON = timedelta(days=366)


def waiver(flag):
    return "structure/" + flag.removeprefix("--")


def declared(profile):
    """Map each exception in one profile to the value it puts in effect."""
    found = {f"afterHtml/{hook}": f"npm run {hook}" for hook in profile.get("afterHtml", [])}
    for path in profile.get("localPlugins", []):
        found[f"localPlugins/{path.removeprefix('plugins/').removesuffix('.mjs')}"] = path
    for kind, inputs in profile.get("workflows", {}).items():
        for key in OVERRIDE_INPUTS & inputs.keys():
            found[f"workflows/{kind}/{key}"] = inputs[key] or "(removed)"
    for key, rule in profile.get("exceptions", {}).items():
        if key in COMMANDS:
            found[key] = rule.get("expected", "")
        elif key.startswith("structure/"):
            found[key] = "myst-tools structure --" + key.removeprefix("structure/")
        else:
            found.setdefault(key, None)
    return found


def signature(base, name, profile, key, value):
    """Describe a workaround independently of the book that uses it."""
    aliases = {name, re.sub(r"([A-Z])", r"-\1", name).lower(), profile.get("exports", {}).get("name", name)}
    for alias in sorted(aliases, key=len, reverse=True):
        value = re.sub(rf"(?<![\w-]){re.escape(alias)}(?![\w-])", "BOOK", value)
    if key in COMMANDS:
        default = commands(base, {"capabilities": [], **profile}).get(key, "").split(" && ")
        steps = value.split(" && ")
        change = [f"+{s}" for s in steps if s not in default] + [f"-{s}" for s in default if s not in steps]
        return f"{key}: " + " ".join(change or [value])
    if key.startswith("workflows/"):
        return f"pre-build-command: {value}"
    return key


def workflow_defaults():
    defaults = {}
    for path, kind in WORKFLOWS.items():
        data = yaml.safe_load((HOME / path).read_text())
        inputs = (data.get("on") or data[True])["workflow_call"]["inputs"]
        defaults[kind] = {key: spec.get("default") for key, spec in inputs.items()}
    return defaults


def redundancies(base, profile, defaults):
    for key, default in DEFAULTS.items():
        if profile.get(key) == default:
            yield f"{key} repeats the default {default!r}"
    if profile.get("themeColor", "").lower() == base["themeColor"].lower():
        yield "themeColor repeats the baseline color"
    for key in ("hiddenPages", "requiredAssets", "localStatic", "localPlugins", "workflows", "exceptions"):
        if key in profile and not profile[key]:
            yield f"{key} is empty"
    if profile.get("figures", {}).get("headers") is False:
        yield "figures.headers repeats the default False"
    if profile.get("exports", {}).get("docx-artifact") is True:
        yield "exports.docx-artifact repeats the default True"
    for kind, inputs in profile.get("workflows", {}).items():
        if not inputs:
            yield f"workflows.{kind} is empty"
        for key, value in inputs.items():
            if kind == "deploy" and key == "pre-build-command" and "exports" in profile:
                yield "workflows.deploy.pre-build-command has no effect because exports owns that step"
            elif value == defaults.get(kind, {}).get(key):
                yield f"workflows.{kind}.{key} repeats the default {value!r}"
    local = profile.get("localStatic", [])
    if local and not profile.get("media"):
        yield "localStatic has no effect without media"
    for path in sorted(set(local) & set(configuration({"media": profile.get("media", [])})[1])):
        yield f"localStatic {path} is already generated from media"
    generated = commands(base, profile)
    for key, rule in profile.get("exceptions", {}).items():
        if key in COMMANDS and rule.get("expected") == generated.get(key):
            yield f"{key} exception repeats the generated command"


def validate(base, profiles):
    """Return problems in the raw contract. These never depend on today's date."""
    errors = []
    if {k: base[k] for k in ("packageManager", "engines")} in base.get("previousToolchains", []):
        errors.append("baseline: previousToolchains repeats the current toolchain")
    defaults = workflow_defaults()
    for name, profile in profiles.items():
        found = [f"Remove redundant override: {item}" for item in redundancies(base, profile, defaults)]
        rules = profile.get("exceptions", {})
        for key, value in declared(profile).items():
            rule = rules.get(key)
            if rule is None:
                found.append(f"Explain {key} under exceptions")
                continue
            if value is None:
                found.append(f"Remove {key} exception, which matches nothing in the profile")
            if (key in COMMANDS) != ("expected" in rule):
                found.append(f"{key}: only command exceptions take an expected command")
            try:
                date.fromisoformat(rule["reviewAfter"])
            except ValueError:
                found.append(f"{key}: invalid reviewAfter date")
        errors += [f"{name}: {item}" for item in found]
    return errors


def register(base, profiles):
    rows = []
    for name, profile in profiles.items():
        for key, value in declared(profile).items():
            if value is not None:
                rows.append({"reason": "", "owner": "", "reviewAfter": "", "retireWhen": "",
                             **profile.get("exceptions", {}).get(key, {}), "book": name, "key": key,
                             "value": value, "group": signature(base, name, profile, key, value)})
    return rows


def repeated(rows):
    groups = defaultdict(set)
    for row in rows:
        groups[row["group"]].add(row["book"])
    return {group: sorted(books) for group, books in sorted(groups.items()) if len(books) > 1}


def relaxed(scripts):
    """Return relaxed flags used by the leading shared verifier steps and any misuse."""
    steps = scripts.get("verify", "").split(" && ")
    used, errors = set(), []
    if len(steps) > 1 and steps[0].startswith("myst-tools verify "):
        errors.append("package.json verify: myst-tools verify takes no arguments")
    if len(steps) > 1 and steps[1].split(" --")[0] == "myst-tools structure":
        for flag in steps[1].split(" ")[2:]:
            if flag in RELAXED:
                used.add(waiver(flag))
            elif flag not in STRICTER:
                errors.append(f"package.json verify: unsupported structure argument {flag!r}")
    return used, errors


def audit_book(profile, scripts, errors, review, accepted, today=None):
    """Apply expiry and waiver rules to one book."""
    today = today or date.today()
    rules = profile.get("exceptions", {})
    used, misuse = relaxed(scripts)
    errors.extend(misuse)
    for key in sorted(used - rules.keys()):
        errors.append(f"package.json verify relaxes a shared check. Register {key} as an exception in Bindery")
    for key, rule in rules.items():
        due = date.fromisoformat(rule["reviewAfter"]) if rule.get("reviewAfter") else None
        message = f"{key} exception expired {due} ({rule.get('owner')})"
        if key.startswith("structure/") and key not in used:
            review.append(f"Remove unused {key} exception from profiles.json")
        if due and today > due:
            # Only command exceptions stop a deployment. Bindery fails on the rest.
            (errors if key in COMMANDS else review).append(message)
        elif due and due - today <= NOTICE:
            review.append(f"{key} exception expires {due} ({rule['owner']})")
        if key not in COMMANDS:
            accepted.append(f"{key} until {due} — {rule['reason']}")
    review.extend(profile.get("sharedCandidates", []))


def annotate(base, profiles):
    """Tell each book's audit which of its exceptions another book also needs."""
    for group, books in repeated(register(base, profiles)).items():
        for book in books:
            others = ", ".join(b for b in books if b != book)
            profiles[book].setdefault("sharedCandidates", []).append(
                f"Candidate for a shared capability: {group} is also used by {others}")


def compare(before, after):
    old, new = ({(r["book"], r["key"]): r["value"] for r in rows} for rows in (before, after))
    return (sorted(new.keys() - old.keys()), sorted(old.keys() - new.keys()),
            sorted(k for k in new.keys() & old.keys() if new[k] != old[k]))


def at_revision(ref):
    def show(name):
        return json.loads(subprocess.check_output(
            ["git", "-C", HOME, "show", f"{ref}:config/myst/{name}.json"], text=True))
    return register(show("baseline"), show("profiles"))


def report(base, profiles, before=None, root=None, book=None, today=None):
    today = today or date.today()
    rows = register(base, profiles)
    groups = repeated(rows)
    if book:
        rows = [r for r in rows if r["book"] == book]
        before = None if before is None else [r for r in before if r["book"] == book]
        groups = {g: b for g, b in groups.items() if book in b}
    errors = []
    for row in rows:
        label, due = f"{row['book']} {row['key']}", date.fromisoformat(row["reviewAfter"])
        row["status"] = "active"
        if today > due:
            row["status"] = "expired"
            errors.append(f"{label} expired {due}")
        elif due - today <= NOTICE:
            row["status"] = f"due in {(due - today).days} days"
        elif due - today > HORIZON:
            row["status"] = "too long"
            errors.append(f"{label} runs to {due}. Review within {HORIZON.days} days")
        if root and row["key"].startswith("structure/"):
            manifest = root / row["book"] / "package.json"
            if not manifest.is_file():
                errors.append(f"{label}: missing checkout {manifest.parent}")
            elif row["key"] not in relaxed(json.loads(manifest.read_text())["scripts"])[0]:
                row["status"] = "unused"
                errors.append(f"{label} is no longer used and can be removed")

    def cell(text):
        return " ".join(str(text).split()).replace("|", "\\|")

    count = len({r["book"] for r in rows})
    lines = ["## MyST exceptions", "", f"{len(rows)} exceptions in {count} of {1 if book else len(profiles)} books."]
    if before is not None:
        added, removed, changed = compare(before, rows)
        lines += ["", f"Change: {len(rows) - len(before):+d} ({len(added)} added, {len(removed)} removed, "
                      f"{len(changed)} changed).", ""]
        reasons = {(r["book"], r["key"]): r["reason"] for r in rows}
        lines += [f"- {verb} `{b}` `{k}`: {cell(reasons[b, k])}"
                  for verb, keys in (("Added", added), ("Changed", changed)) for b, k in keys]
        lines += [f"- Retired `{b}` `{k}`" for b, k in removed]
    if rows:
        lines += ["", "| Book | Exception | Status | Review by | Owner | Reason | Retire when |",
                  "|---|---|---|---|---|---|---|"]
        for r in sorted(rows, key=lambda r: (r["reviewAfter"], r["book"], r["key"])):
            lines.append("| " + " | ".join(cell(r[k]) for k in (
                "book", "key", "status", "reviewAfter", "owner", "reason", "retireWhen")) + " |")
    if groups:
        lines += ["", "### Candidates for a shared capability", ""]
        lines += [f"- `{g}`: {', '.join(b)}" for g, b in groups.items()]
    if errors:
        lines += ["", "### Fix", ""] + [f"- {e}" for e in errors]
    print("\n".join(lines))
    return int(bool(errors))
