"""Reject book exceptions, redundant settings and bypasses of shared infrastructure."""
import hashlib
import json
from pathlib import Path
import re
import subprocess

import yaml

from .myst_contract import commands
from .myst_media import ROOT as MEDIA_SOURCE, assets, configuration, preparation
from .myst_package import HOME, SOURCE
from .myst_shared import renderer_pins

# Settings that describe what a book needs. Extend Bindery to support a new need.
CONFIGURATION = {"capabilities", "figureExtras", "smokeChapter", "themeColor", "quizGenerator", "sourceFormat", "pythonSources", "spelling", "memory", "printBackend",
                 "hiddenPages", "requiredAssets", "canary", "docxNavigation", "localStatic", "media", "exports", "visualSamples"}
# Retired per-book overrides. Kept only to name them when they reappear.
WORKAROUNDS = {"afterHtml", "localPlugins", "exceptions", "workflows"}
STRICTER = {"--print", "--no-unused-images"}
RELAXED = {"--allow-unused-footnotes"}
# Shell syntax that can hide a failure in a verification step.
BYPASS = re.compile(r"[|;&`#<>\n]|\$\(|^\s*(!|:|(true|exit)\b)|--allow-")
# Book wrappers that the adapter checks require to call these shared tools.
ADAPTERS = {"build-exports.sh", "check-figures.sh", "fetch-exports.sh", "export-metadata.mjs"}
EXTERNAL = "{http,https}://**"
MODULES = (".mjs", ".js", ".cjs", ".py", ".sh")
MANAGED_STEP = re.compile(r"(?<![\w.-])(myst-tools\s+(pwa|check-site|check-toolchain|verify|structure|rendered)"
                          r"|myst-prepare-h5p|myst\s+(start|build\s+--html)|scripts/(keyboard|media-reader)\.mjs)\b")


def typst(profile):
    return profile.get("printBackend") == "typst" or bool(
        profile.get("workflows", {}).get("deploy", {}).get("setup-typst"))


def declared(profile):
    """Map each retired override in a raw profile, current or historical, to its value."""
    found = {f"afterHtml/{hook}": f"npm run {hook}" for hook in profile.get("afterHtml", [])}
    for path in profile.get("localPlugins", []):
        found[f"localPlugins/{path.removeprefix('plugins/').removesuffix('.mjs')}"] = path
    for kind, inputs in profile.get("workflows", {}).items():
        if "pre-build-command" in inputs:
            found[f"workflows/{kind}/pre-build-command"] = inputs["pre-build-command"] or "(removed)"
    for key, rule in profile.get("exceptions", {}).items():
        found.setdefault(key, rule.get("expected", key))
    return found


def redundancies(base, profile):
    if profile.get("themeColor", "").lower() == base["themeColor"].lower():
        yield "themeColor repeats the baseline color"
    if profile.get("docxNavigation") is False:
        yield "docxNavigation repeats the default False"
    for key in ("hiddenPages", "requiredAssets", "localStatic"):
        if key in profile and not profile[key]:
            yield f"{key} is empty"
    local = profile.get("localStatic", [])
    if local and not profile.get("media"):
        yield "localStatic has no effect without media"
    for path in sorted(set(local) & set(configuration({"media": profile.get("media", [])})[1])):
        yield f"localStatic {path} is already generated from media"


def validate(base, profiles):
    """Return problems in the raw contract. These never depend on today's date."""
    errors = []
    if {k: base[k] for k in ("packageManager", "engines")} in base.get("previousToolchains", []):
        errors.append("baseline: previousToolchains repeats the current toolchain")
    for name, profile in profiles.items():
        found = [f"Remove redundant override: {item}" for item in redundancies(base, profile)]
        found += [f"{key} is not accepted. Book exceptions are retired; add a shared capability to Bindery"
                  for key in sorted(WORKAROUNDS & profile.keys())]
        errors += [f"{name}: {item}" for item in found]
    return errors


def relaxed(scripts):
    """Return problems in the verification chain."""
    steps = scripts.get("verify", "").split(" && ")
    errors = []
    if len(steps) < 2:
        return errors
    if steps[0].startswith("myst-tools verify "):
        errors.append("package.json verify: myst-tools verify takes no arguments")
    if steps[1].split(" --")[0] == "myst-tools structure":
        for flag in steps[1].split(" ")[2:]:
            if flag in RELAXED:
                errors.append(f"package.json verify relaxes a shared check with {flag}. Fix the reported content")
            elif flag not in STRICTER:
                errors.append(f"package.json verify: unsupported structure argument {flag!r}")
    for step in steps[2:]:
        # Follow local aliases so a wrapper cannot swallow a failure either.
        chain, seen = [step], set()
        while chain:
            command = chain.pop()
            if BYPASS.search(command.replace(" && ", " ")):
                errors.append(f"package.json verify step {command!r} can bypass a failed check")
            for alias in re.findall(r"npm (?:run ([\w:.-]+)|(test))\b", command):
                key = alias[0] or alias[1]
                if key in scripts and key not in seen:
                    seen.add(key)
                    chain.append(scripts[key])
    return errors


def command_errors(base, profile, scripts):
    """Only generated commands and hooks may touch the shared build steps."""
    generated = {**commands(base, profile), **preparation(profile)}
    owned = set(generated) | {"verify", "test"}
    errors = []
    for key, command in scripts.items():
        if key in generated or not isinstance(command, str):
            continue
        hook = re.fullmatch(r"(?:pre|post)(.+)", key)
        if hook and (hook[1] in owned or hook[1] in ("h5p:prepare", "check:toolchain")):
            errors.append(f"package.json {key} is not a generated lifecycle hook")
        elif key == "test" and command == "npm run check":
            continue
        elif key != "verify" and (command in generated.values() or MANAGED_STEP.search(command)):
            errors.append(f"package.json {key} duplicates a managed command")
    return errors


def rule_errors(profile, rules):
    """Allow only the shared rules and those that a declared capability needs."""
    caps = set(profile.get("capabilities", []))
    errors = []
    for rule in rules:
        name, severity = rule.get("rule") or rule.get("id"), rule.get("severity")
        keys = rule.get("keys", [])
        extra = set(rule) - {"rule", "id", "severity", "keys", "paths"}
        allowed = False
        if name == "doi-link-valid":
            allowed = severity == "ignore" and not keys and "paths" not in rule
        elif name == "link-resolves" and keys and "paths" not in rule:
            if severity == "ignore":
                allowed = all(k == EXTERNAL or (typst(profile) and re.fullmatch(
                    r"\.\./exports/[\w/-]+\.(pdf|docx)", k)) for k in keys)
            elif severity == "warn":
                allowed = "audio" in caps and keys == ["spotify:track:*"]
        elif name == "static-action-file-copied":
            allowed = bool(keys == [] and "paths" not in rule and (
                ("exports" in profile and severity == "warn") or (typst(profile) and severity in ("warn", "ignore"))))
        elif name in ("tex-renders", "docx-renders"):
            allowed = ("export" in profile.get("media", []) and severity == "warn"
                       and not keys and rule.get("paths") == ["chapters/*.md"])
        if extra or not allowed:
            errors.append(f"myst.yml error rule {name!r} ({severity}) relaxes validation beyond the declared capabilities")
    return errors


def side_jobs(kind, profile, scripts):
    """Content checks that may run beside the shared figure job."""
    if kind != "figures":
        return set()
    caps = profile.get("capabilities", [])
    jobs = {cap for cap in ("audio", "notation") if cap in caps}
    if "check:visuals" in scripts:
        jobs.add("visuals")
    return jobs


def workflow_errors(book, profile, scripts):
    expected = {"ci", "deploy"}
    for kind, needed in (("exports", "exports" in profile), ("figures", profile.get("figures")),
                         ("export-smoke", profile.get("smokeChapter"))):
        if needed:
            expected.add(kind)
    errors = []
    folder = book / ".github/workflows"
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        name, kind = f".github/workflows/{path.name}", path.stem
        if path.suffix != ".yml" or kind not in expected:
            errors.append(f"{name} is not a workflow declared by the book profile")
            continue
        if kind in ("ci", "deploy"):
            continue  # Compared byte for byte.
        jobs = (yaml.safe_load(path.read_text()) or {}).get("jobs", {})
        callers = [job for job in jobs.values() if "uses" in job or "steps" not in job]
        if len(callers) != 1 or set(callers[0]) - {"uses", "with"}:
            errors.append(f"{name} needs one unconditional call to the shared workflow")
        for key, job in jobs.items():
            if job in callers:
                continue
            if key not in side_jobs(kind, profile, scripts):
                errors.append(f"{name} job {key} is not supported for this book profile")
            elif (job.get("continue-on-error") or "if" in job
                  or any(step.get("continue-on-error") for step in job["steps"])):
                errors.append(f"{name} job {key} must be able to fail")
    return errors


_SHARED = {}


def shared_modules():
    if not _SHARED:
        sources = [*SOURCE.glob("*"), *SOURCE.glob("pwa/*"), *MEDIA_SOURCE.glob("*"),
                   *(HOME / "config/myst/shared").glob("*")]
        for source in sources:
            if source.suffix in MODULES and source.is_file():
                _SHARED[source.name] = hashlib.sha256(source.read_bytes()).hexdigest()
    return _SHARED


def copy_errors(book, profile):
    """Shared tools stay in their packages or in the copies a profile selects."""
    managed, shared = assets(profile), shared_modules()
    digests = set(shared.values())
    errors = []
    for folder in ("scripts", "plugins"):
        for path in sorted((book / folder).rglob("*")):
            relative = path.relative_to(book).as_posix()
            if path.suffix not in MODULES or not path.is_file() or relative in managed:
                continue
            if relative in {f"scripts/{name}" for name in ADAPTERS}:
                if hashlib.sha256(path.read_bytes()).hexdigest() in digests:
                    errors.append(f"{relative} copies a shared module")
            elif path.name in shared or hashlib.sha256(path.read_bytes()).hexdigest() in digests:
                errors.append(f"{relative} duplicates a shared Bindery module. Use the package or select it in the profile")
    if figures := profile.get("figures"):
        text = (book / "requirements-figures.txt").read_text()
        before, _, rest = text.partition("# Bindery renderer pins")
        local = before + rest.partition("# End Bindery renderer pins")[2]
        pin = re.compile(r"(?m)^\s*([A-Za-z0-9][\w.-]*)")
        owned = {n.lower() for n in pin.findall(renderer_pins(figures))}
        for name in sorted(owned & {n.lower() for n in pin.findall(local)}):
            errors.append(f"requirements-figures.txt repeats the shared pin {name}")
    return errors


def audit_book(book, base, profile, scripts, rules, errors):
    errors.extend(relaxed(scripts))
    errors.extend(command_errors(base, profile, scripts))
    errors.extend(rule_errors(profile, rules))
    errors.extend(workflow_errors(book, profile, scripts))
    errors.extend(copy_errors(book, profile))


def register(profiles):
    return sorted((name, key) for name, profile in profiles.items() for key in declared(profile))


def at_revision(ref):
    """Read the register of an earlier revision, including those that allowed exceptions."""
    return register(json.loads(subprocess.check_output(
        ["git", "-C", HOME, "show", f"{ref}:config/myst/profiles.json"], text=True)))


def report(profiles, before=None, root=None, book=None):
    rows = register(profiles)
    if book:
        profiles = {book: profiles[book]}
        rows = [r for r in rows if r[0] == book]
        before = None if before is None else [r for r in before if r[0] == book]
    errors = [f"{name} {key}" for name, key in rows]
    affected = {name for name, _ in rows}
    count = len(rows)
    for name in profiles if root else ():
        manifest = Path(root) / name / "package.json"
        if not manifest.is_file():
            errors.append(f"{name}: missing checkout {manifest.parent}")
            continue
        problems = relaxed(json.loads(manifest.read_text())["scripts"])
        errors += [f"{name}: {problem}" for problem in problems]
        count += len(problems)
        if problems:
            affected.add(name)
    lines = ["## MyST exceptions", "", f"{count} exceptions in {len(affected)} of {len(profiles)} books."]
    if before is not None:
        removed = sorted(set(before) - set(rows))
        lines += ["", f"Registered exceptions changed by {len(rows) - len(before):+d}.", ""]
        lines += [f"- Retired `{name}` `{key}`" for name, key in removed]
    if errors:
        lines += ["", "### Fix", ""] + [f"- {error}" for error in errors]
    print("\n".join(line.rstrip() for line in lines).rstrip())
    return int(bool(errors))
