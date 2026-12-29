"""Compare local MyST books with the Bindery contract. Read-only by default."""
import argparse
from datetime import date
import json
from pathlib import Path
import re
import runpy
import subprocess

import jsonschema
import yaml

from lib.myst_media import assets, styles, preparation, configuration, render_yaml
from lib.myst_shared import BLOCKS, adapter_errors, render_block
from lib.myst_contract import BASE_CONFIG, commands, extend, navigation_errors, transition_review
from lib.myst_package import MEDIA, MEDIA_VERSION, PACKAGE, READING_HISTORY, RULES, SOURCE, package_status, requirements, verify_package
from lib.myst_sync import END_STYLE, READING, STYLE, apply, plan, preview, sha
from lib.myst_tools import TOOLS, render_tool
from lib.myst_infrastructure import DEPENDABOT, WORKFLOWS, render

HOME = Path(__file__).resolve().parents[1]
CONFIG = HOME / "config/myst"
inspect_book = runpy.run_path(str(HOME / "scripts/audit-myst-fleet.py"))["inspect_book"]
DEPLOY = ".github/workflows/deploy.yml"


def load(path):
    return json.loads(path.read_text())


def contract():
    base = load(CONFIG / "baseline.json")
    profiles = load(CONFIG / "profiles.json")
    jsonschema.validate({"baseline": base, "profiles": profiles}, load(CONFIG / "contract.schema.json"))
    if release := base.get("transition"):
        date.fromisoformat(release["reviewDate"])
        if release["from"] == base["version"] or set(release["previous"]) - targets(base, profiles).keys():
            raise ValueError("Invalid transition version or book")
    verify_package(base)
    for path in ("pwa/offline.html", "pwa/service-worker.js"):
        if sha((SOURCE / path).read_bytes()) != base["files"][path]["sha256"]:
            raise ValueError(f"Update the shared {path} fingerprint")
    for name, profile in profiles.items():
        if not profile.get("cacheFromPath"):
            profile["cacheSlug"] = re.sub(r"([A-Z])", r"-\1", name).lower()
        if ("figures" in profile["capabilities"]) != ("figures" in profile):
            raise ValueError(f"{name} needs both a figures profile and capability")
        profile["siteCheck"] = True
        profile["capabilities"].insert(0, "pwa")
        for exception in profile.get("exceptions", {}).values():
            date.fromisoformat(exception["reviewAfter"])
        if set(profile["capabilities"]) - RULES.keys():
            raise ValueError(f"{name} uses an undefined capability")
    names = {r["name"] for r in load(HOME / "structure/repos.json")["repos"]
             if r.get("isBook") and r.get("format") == "myst" and r["status"] == "active"}
    if names != set(profiles):
        raise ValueError(f"Catalog/profile mismatch: {sorted(names.symmetric_difference(profiles))}")
    for key, versions in base.get("previousPins", {}).items():
        if key not in base["pins"] or base["pins"][key] in versions:
            raise ValueError(f"Invalid previousPins entry for {key}")
    for path, kind in WORKFLOWS.items():
        workflow = yaml.load((HOME / path).read_text(), Loader=yaml.BaseLoader)
        inputs = workflow["on"]["workflow_call"]["inputs"]
        if inputs["node-version"]["default"] != base["engines"]["node"].removeprefix(">="):
            raise ValueError(f"{path} default Node version differs from the baseline")
        for name, profile in profiles.items():
            options = profile.get("workflows", {}).get(kind, {})
            unknown = set(options) - inputs.keys()
            if unknown:
                raise ValueError(f"{name} unknown {kind} inputs {unknown}")
    if sha(READING.read_bytes()) != base["files"][STYLE]["sha256"]:
        raise ValueError("Update the shared reading stylesheet fingerprint")
    return base, profiles


def targets(base, profiles):
    template = {"capabilities": ["pwa"], "siteCheck": True, "hiddenPages": ["sources"]}
    return {base["template"]: template, **profiles}


def audit(book, base, profile, reference):
    errors, review, accepted, changes = [], [], [], []
    files = {}
    exceptions = profile.get("exceptions", {})

    for key, rule in exceptions.items():
        if rule.get("reviewAfter") and date.today() > date.fromisoformat(rule["reviewAfter"]):
            errors.append(f"{key} exception expired {rule['reviewAfter']} ({rule['owner']})")

    def compare(path, field, actual, expected):
        if actual != expected:
            errors.append(f"{path} {field} expected {expected!r}, found {actual!r}")

    def override(key, default):
        if key in exceptions:
            if exceptions[key]["expected"] == default:
                review.append(f"Remove redundant {key} exception from profiles.json")
            accepted.append(f"{key} — {exceptions[key]['reason']}")
            return exceptions[key]["expected"]
        return default

    pkg = load(book / "package.json")
    scripts = pkg["scripts"]
    # Accept callers from before myst-tools 2.8 until every book has upgraded.
    old_rendered = "python3 scripts/verify_rendered.py"
    if any(old_rendered in command.split(" && ") for command in scripts.values()):
        review.append("Replace scripts/verify_rendered.py in package.json with myst-tools rendered")
        scripts = {key: " && ".join("myst-tools rendered" if step == old_rendered else step
                                    for step in command.split(" && ")) for key, command in scripts.items()}
        pkg = dict(pkg, scripts=scripts)
    lock = load(book / "package-lock.json")["packages"]
    rendered = profile
    if "toolsVersion" in base:
        # Keep existing 2.5 callers buildable while Bindery and npm roll out first.
        legacy = (pkg["devDependencies"].get(PACKAGE) == "2.5.0"
                  and "<!-- Bindery standard -->" not in (book / "AGENTS.md").read_text())
        rules = profile
        if legacy:
            rules = dict(profile, capabilities=[k for k in profile["capabilities"] if k != "figures"])
            rendered = {k: v for k, v in profile.items() if k != "figures"}
            review.append("Migrate shared blocks and adapters with the 2.6 release")
        else:
            errors.extend(adapter_errors(book, profile, scripts))
            for path in BLOCKS:
                if path == "requirements-figures.txt" and not profile.get("figures"):
                    continue
                original = (book / path).read_bytes()
                expected_block = render_block(path, original.decode(), profile).encode()
                if original != expected_block:
                    changes.append(path)
                    files[path] = dict(status="migration", sha256=sha(original), expected=sha(expected_block))
        errors.extend(requirements(book, rules, pkg))
        # Books pick up a release from their own Dependabot update.
        if note := package_status(pkg, lock):
            review.append(note)
        if MEDIA in pkg.get("devDependencies", {}):
            if note := package_status(pkg, lock, MEDIA, MEDIA_VERSION):
                review.append(note)
    compare("package.json", "private", pkg.get("private"), True)
    expected = {key: base[key] for key in ("packageManager", "engines")}
    actual = {key: pkg.get(key) for key in expected}
    toolchain = {}
    if actual != expected and actual in base.get("previousToolchains", []):
        toolchain = expected
        expected = actual
        compare("package-lock.json", "engines", lock[""].get("engines"), actual["engines"])
    for key, value in expected.items():
        compare("package.json", key, pkg.get(key), value)
    major = expected["engines"]["node"].removeprefix(">=")
    for path in (".nvmrc", ".node-version"):
        data = (book / path).read_bytes()
        compare(path, "Node major", data.decode().strip(), major)
        if toolchain and major != base["engines"]["node"].removeprefix(">="):
            changes.append(path)
            files[path] = dict(status="migration", sha256=sha(data))
    compare(DEPENDABOT, "pip coverage", profile.get("pip", False), any(book.glob("requirements*.txt")))
    dev = pkg.get("devDependencies", {})
    first = [name for name in ("mystmd", "sharp", "yaml") if name in dev]
    compare("package.json", "devDependency order", list(dev), first + sorted(set(dev) - set(first)))
    upgrades = {}
    for key, pin in base["pins"].items():
        if key == "mystmd" or key in dev or key in pkg.get("dependencies", {}):
            current = dev.get(key)
            if current != pin and current in base.get("previousPins", {}).get(key, []):
                upgrades[key] = pin
                pin = current  # Only migrate when both lockfile entries agree.
            compare("package.json", key, dev.get(key), pin)
            compare("package-lock.json", key, lock[""].get("devDependencies", {}).get(key), pin)
            compare("package-lock.json", key, lock.get("node_modules/" + key, {}).get("version"), pin)
    if upgrades or toolchain:
        for path in ("package.json", "package-lock.json"):
            changes.append(path)
            files[path] = dict(status="migration", sha256=sha((book / path).read_bytes()))
    for key in base["requiredScripts"]:
        if not isinstance(scripts.get(key), str) or not scripts[key].strip():
            errors.append(f"package.json missing script {key}")
    verify = scripts.get("verify", "").split(" && ")[0]
    wrapper = book / "scripts/verify-book.mjs"
    if verify == "node scripts/verify-book.mjs" and wrapper.is_file():
        if not re.search(r"^import .*['\"]@quadriviumpress/myst-tools/verify['\"]", wrapper.read_text(), re.M):
            errors.append("scripts/verify-book.mjs must import the shared verifier")
    elif verify != "myst-tools verify":
        errors.append("package.json verify must start with the shared verifier")
    if "myst-tools structure" not in " ".join(scripts.get("verify", "").split(" && ")[1:2]):
        review.append("Run myst-tools structure right after myst-tools verify, and book checks in check:project")
    if "test" in scripts and scripts["test"] != "npm run check":
        if scripts.get("verify", "").split(" && ").count("npm test") != 1:
            errors.append("package.json verify must run tests exactly once")
    for key, command in commands(base, profile).items():
        expected = override(key, command)
        if profile.get("siteCheck") and key in ("build", "check", "deploy"):
            expected += " && myst-tools check-site"
        compare("package.json", key, scripts.get(key), expected)
    search = {}
    if profile.get("siteCheck"):
        try:
            checks = load(book / "scripts/site-check.json")
            jsonschema.validate(checks, load(CONFIG / "site-check.schema.json"))
            search = checks.get("search", {})
            compare("scripts/site-check.json", "themeColor", checks.get("themeColor"), profile.get("themeColor"))
            if not any(search.values()):
                errors.append("scripts/site-check.json needs a searchable page")
            for slug in profile.get("hiddenPages", []):
                compare("scripts/site-check.json", slug, search.get(slug), False)
            for asset in profile.get("requiredAssets", []):
                if asset not in checks.get("required", []):
                    errors.append(f"scripts/site-check.json must require {asset}")
                if asset not in checks.get("staticFiles", []) and not any(
                        asset.startswith(d + "/") for d in checks.get("staticDirs", [])):
                    errors.append(f"scripts/site-check.json needs a stable URL for {asset}")
        except jsonschema.ValidationError as exc:
            errors.append(f"scripts/site-check.json {exc.json_path}: {exc.message}")
        except (OSError, ValueError) as exc:
            errors.append(f"scripts/site-check.json: {exc}")

    config = yaml.safe_load((book / "myst.yml").read_text())
    if config.get("extends") == BASE_CONFIG:
        config = extend(yaml.safe_load((SOURCE / "myst.base.yml").read_text()), config)
    else:
        errors.append(f"myst.yml must extend {BASE_CONFIG}")
    project, site = config["project"], config["site"]
    for field in ("title", "short_title", "github", "license", "toc"):
        if not project.get(field):
            errors.append(f"myst.yml missing project.{field}")
    compare("myst.yml", "project.open_access", project.get("open_access"), True)
    compare("myst.yml", "site.template", site.get("template"), "book-theme")
    rules = {r.get("rule"): r for r in project.get("error_rules", []) if r.get("severity") == "ignore"}
    if "doi-link-valid" not in rules or "{http,https}://**" not in rules.get("link-resolves", {}).get("keys", []):
        errors.append("myst.yml missing external link or DOI ignore rule")
    for path in ("README.md", "SOURCES.md", "AGENTS.md"):
        if not (book / path).is_file():
            errors.append(f"Missing {path}")
    agents = (book / "AGENTS.md").read_text() if (book / "AGENTS.md").exists() else ""
    for heading in ("Standard", "Commands", "Intentional differences", "Presentation gap"):
        if not re.search(rf"^## {heading}\s*$", agents, re.M):
            review.append(f"AGENTS.md missing heading {heading}")

    gap = agents.partition("## Presentation gap")[2].split("\n## ")[0].strip()
    gap = re.sub(r"\]\((?!https?://)([^)]+)\)", rf"](https://github.com/QuadriviumPress/{book.name}/blob/main/\1)", gap)
    editorial = inspect_book(book.parent, book.name)
    if editorial["missing_toc_files"] or not editorial["toc_pages"]:
        errors.append(f"myst.yml incomplete TOC {editorial['missing_toc_files']}")
    caps = editorial["capabilities"]
    caps["figures"] = (book / "requirements-figures.txt").is_file()
    caps.update(pwa="pwa" in scripts.get("build", "") and (book / "pwa/service-worker.js").is_file(),
                rendered="myst-tools rendered" in scripts.get("build", ""))
    for field in ("animations", "audio", "notation"):
        caps[field] = any((root / field).is_dir() for root in (book, book / "assets")) or caps.get(field, False)
    observed = sorted(k for k, v in caps.items() if v)
    compare("profiles.json", "capabilities", observed, sorted(profile["capabilities"]))

    style = STYLE
    compare("myst.yml", "site.options.style", site.get("options", {}).get("style"), style)
    if "animation" in profile.get("media", []) and not (book / "animations/lib/style.js").is_file():
        errors.append("Missing local animation palette animations/lib/style.js")
    for name, source in assets(profile).items():
        data = (book / name).read_bytes()
        if data != source.read_bytes():
            changes.append(name)
            files[name] = dict(status="migration", sha256=sha(data), expected=sha(source.read_bytes()))
    for path, spec in base["files"].items():
        if path == STYLE:
            original = (book / style).read_bytes()
            prefix, marker, local = original.partition(END_STYLE)
            status = "match"
            if not marker or END_STYLE in local:
                errors.append(f"{style} needs one shared reading styles block")
                status = "error"
            elif sha(prefix + marker) != spec["sha256"]:
                previous = base.get("transition", {}).get("previous", {}).get(book.name, {})
                if (book != reference or style in previous) and sha(prefix + marker) in spec.get("previous", []):
                    changes.append(style)
                    status = "migration"
                elif sha(prefix + marker) in READING_HISTORY:
                    review.append(f"{style} has earlier shared reading styles. The verifier updates them")
                    status = "review"
                else:
                    errors.append(f"{style} contains unrecognized shared reading styles")
                    status = "error"
            if profile.get("media"):
                try:
                    updated = styles(profile, local.decode()).encode()
                    if updated != local:
                        local = updated
                        status = "migration"
                        if style not in changes:
                            changes.append(style)
                except ValueError as exc:
                    errors.append(str(exc))
            files[style] = dict(status=status, sha256=sha(original), expected=sha(READING.read_bytes() + local),
                                shared=sha(prefix + marker))
            continue
        target = book / path
        actual = sha(target.read_bytes()) if target.is_file() else "absent"
        expected = spec["sha256"]
        status = "match"
        if book != reference and (path in WORKFLOWS or path == DEPENDABOT):
            expected = sha(render(path, (reference / path).read_text(), rendered).encode())
            if expected != spec["sha256"]:
                status = "profile"
                if actual == expected:
                    accepted.append(f"{path} matches book profile")
        if path in TOOLS and book != reference:
            source = (reference / path).read_text()
            expected = sha(render_tool(path, source, base, profile).encode())
            if expected != spec["sha256"]:
                status = "profile"
        if actual != expected:
            if (book != reference
                    and (path in TOOLS or path in WORKFLOWS or path == DEPENDABOT or spec["ownership"] == "managed")
                    and actual in spec.get("previous", [])):
                status = "migration"
                changes.append(path)
            elif book == reference or path in TOOLS or (actual == "absent" and path != "css/custom.css"):
                status = "error"
                errors.append(f"{path} expected {expected[:12]}, found {actual[:12]}")
            elif path in WORKFLOWS or path == DEPENDABOT:
                status = "error"
                errors.append(f"{path} differs from the template with declared profile inputs")
            else:
                status = "review"
                review.append(path)
        files[path] = dict(status=status, sha256=actual, expected=expected)
    workflows = {}
    for kind in ("ci", "deploy"):
        path = f".github/workflows/{kind}.yml"
        if not (book / path).exists() or path in changes:
            continue
        jobs = yaml.safe_load((book / path).read_text())["jobs"]
        caller = f"QuadriviumPress/bindery/{path}@main"
        workflows[kind] = [job.get("with", {}) for job in jobs.values() if job.get("uses") == caller]
        if not workflows[kind]:
            errors.append(f"{path} missing {caller}")
    # Shared plugins and the print workflow must not drift back into local copies.
    media = profile.get("media", [])
    expected, static = configuration(profile)
    compare("myst.yml", "shared plugins and local plugins in order", project.get("plugins", []), expected)
    for path in profile.get("localPlugins", []):
        if not (book / path).is_file():
            errors.append(f"Missing local plugin {path}")
    if media:
        compare("myst.yml", "static_files", project.get("static_files", []), static)
        text = (book / "myst.yml").read_text()
        try:
            compare("myst.yml", "generated configuration", text == render_yaml(profile, text), True)
        except ValueError as exc:
            errors.append(str(exc))
        for key, cmd in preparation(profile, dev.get(MEDIA, MEDIA_VERSION)).items():
            compare("package.json", key, scripts.get(key), cmd)
        for name in ["fflate"] + (["h5p-standalone"] if "h5p" in media else []):
            if name not in dev:
                errors.append(f"Missing media dependency {name}")
    compare("package.json", MEDIA, MEDIA in pkg["devDependencies"], bool(profile.get("media")))
    for hook in profile.get("afterHtml", []):
        if not scripts.get(hook):
            errors.append(f"Missing post-build script {hook}")
    for plugin in ("simulation", "animation", "video", "h5p", "export"):
        if (book / f"plugins/{plugin}.mjs").exists():
            errors.append(f"Replace plugins/{plugin}.mjs with {MEDIA}")
    exports = book / ".github/workflows/exports.yml"
    if exports.exists() or "exports" in profile:
        jobs = yaml.safe_load(exports.read_text())["jobs"]
        job = jobs.get("exports", {})
        compare("exports.yml", "workflow", job.get("uses"),
                "QuadriviumPress/bindery/.github/workflows/exports.yml@main")
        compare("exports.yml", "inputs", job.get("with", {}), profile.get("exports"))
    nav = navigation_errors(project, site)
    if profile.get("siteCheck") and search.get("sources") is not False:
        nav.append("scripts/site-check.json must check sources search exclusion")
    pending = transition_review(book, base, changes, nav)
    if pending:
        review.append(pending)
    else:
        errors.extend(nav)
    return dict(book=book.name, transition=pending, upgrades=upgrades, toolchain=toolchain, errors=errors, review=review, accepted=accepted, changes=changes,
                files=files, workflow_inputs=workflows, presentation_gap=gap, capabilities=observed, scripts=scripts, style=site.get("options", {}).get("style"),
                editorial=editorial)


def sync(book, reference, result, write=False, base=None, profile=None):
    updates = plan(book, reference, result, base, profile)
    if write:
        apply(updates)
    return preview(updates)


def markdown(results, version):
    print(f"# MyST inventory v{version}\n")
    print("Local source snapshot. Review counts include harmless file differences. "
          "Alt findings are candidates for editorial inspection. Builds were not measured.\n")
    print("| Book | Pages | Alt | Errors | Review | Migrations | Capabilities |")
    print("|---|---:|---:|---:|---:|---:|---|")
    for row in results:
        ed = row.get("editorial", {})
        print(f"| {row['book']} | {ed.get('existing_pages', '-')}/{ed.get('toc_pages', '-')} "
              f"| {len(ed.get('findings', []))} | {len(row['errors'])} | {len(row['review'])} "
              f"| {len(row['changes'])} | {', '.join(row.get('capabilities', []))} |")
    print("\n## Editorial coverage\n")
    print("Counts are pages with a recognized heading, bold label or directive. "
          "A dash means the audit found no matching markup. "
          "The last column counts solution directives needing a link or visibility review.\n")
    print("| Book | Objectives | Examples | Exercises | Solutions | Summaries | Solutions to review |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for row in results:
        ed = row.get("editorial")
        if ed:
            counts = " | ".join(str(n or "—") for n in ed["element_pages"].values())
            print(f"| {row['book']} | {counts} | {len(ed['solution_review'])} |")
    for row in results:
        print(f"\n## {row['book']}\n")
        for key, label in (("errors", "Correct"), ("changes", "Preview migration for"),
                           ("review", "Review"), ("accepted", "Recognized variation in")):
            for item in row[key]:
                print(f"- {label} `{item}`")
        if "scripts" in row:
            print(f"- Stylesheet `{row['style'] or 'theme default'}`")
            for kind, inputs in row["workflow_inputs"].items():
                if row["files"][f".github/workflows/{kind}.yml"]["status"] in ("review", "profile"):
                    print(f"- {kind} inputs `{json.dumps(inputs, sort_keys=True)}`")
            if row["presentation_gap"]:
                print("- Presentation gap recorded by the book")
                print("\n".join(("> " + line).rstrip() for line in row["presentation_gap"].splitlines()))
            print(f"\n- Verification runs `{row['scripts'].get('verify')}`")


def ci_report(results, version):
    """Return a failing status for mechanical drift and list editorial review separately."""
    print(f"## MyST drift v{version}\n")
    failed = False
    for row in results:
        blocking = list(row["errors"])
        if not row.get("transition"):
            blocking.extend(f"Pending migration for {path}" for path in row["changes"])
        review = list(row["review"])
        editorial = row.get("editorial", {})
        for issue in editorial.get("findings", []):
            messages = review if issue["kind"] == "figure-weak-alt" else blocking
            messages.append(f"{issue['path']}:{issue['line']} {issue['kind']}")
        for solution in editorial.get("solution_review", []):
            location = f"{solution['path']}:{solution['line']}"
            if not solution["linked"]:
                blocking.append(f"{location} Unknown exercise target {solution['target']!r}")
            if not solution["dropdown"]:
                review.append(f"{location} Check visibility of solution {solution['target']!r}")
        failed |= bool(blocking)
        print(f"### {row['book']} — {'failed' if blocking else 'passed'}\n")
        print(f"{editorial.get('existing_pages', 0)} pages, {len(blocking)} blocking, {len(review)} for review\n")
        for category, messages in (("Fix", blocking), ("Review", review)):
            # Indent untrusted file contents as code and keep diagnostics on one line.
            for message in messages[:40]:
                print(f"    {category} {' '.join(message.split())[:500]}")
            if len(messages) > 40:
                print(f"    {len(messages) - 40} more. Run the JSON audit for the full list.")
        if blocking or review:
            print()
        if row["changes"]:
            print(f"Preview with `python3 scripts/myst_drift.py --book {row['book']} --dry-run`.\n")
    return int(failed)


def collect(reference, base, profiles, book=None):
    results = []
    for name, profile in profiles.items():
        if book and name not in (book, reference.name):
            continue
        try:
            row = audit(reference.parent / name, base, profile, reference)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, yaml.YAMLError) as exc:
            row = dict(book=name, errors=[str(exc)], changes=[], review=[], accepted=[])
        results.append(row)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HOME.parent)
    parser.add_argument("--book")
    mode = parser.add_mutually_exclusive_group()
    for arg in ("json", "check", "dry-run", "write"):
        mode.add_argument("--" + arg, action="store_true")
    mode.add_argument("--ci", action="store_true",
                      help="Check structural and accessibility rules with a concise CI summary")
    args = parser.parse_args()
    base, profiles = contract()
    reference = args.root.resolve() / base["template"]
    profiles = targets(base, profiles)
    if args.book and args.book not in profiles:
        parser.error("Unknown book")
    if args.write and not args.book:
        parser.error("--write requires one --book")
    results = collect(reference, base, profiles, args.book)
    if args.ci:
        return ci_report(results, base["version"])
    errors = any(row["errors"] for row in results)
    if args.write and results[-1].get("files", {}).get(DEPLOY, {}).get("status") == "review":
        parser.error("Unrecognized deployment workflow. Review it manually.")
    if args.json:
        print(json.dumps(dict(version=base["version"], results=results), indent=2))
    elif args.dry_run or args.write:
        if errors:
            parser.error(str([(r["book"], r["errors"]) for r in results if r["errors"]]))
        for row in results:
            if row["changes"] and (not args.write or row["book"] == args.book):
                try:
                    print(sync(reference.parent / row["book"], reference, row, args.write, base, profiles[row["book"]]))
                except (ValueError, KeyError, OSError, subprocess.SubprocessError) as exc:
                    parser.error(str(exc))
    else:
        markdown(results, base["version"])
    return int(errors or (args.check and any(row["changes"] for row in results)))


if __name__ == "__main__":
    raise SystemExit(main())
