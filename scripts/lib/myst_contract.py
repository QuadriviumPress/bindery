"""Shared command composition and narrowly scoped release transitions."""
from datetime import date
import hashlib


def commands(base, profile):
    result = base["commands"].copy()
    if "rendered" in profile["capabilities"]:
        verify = " && myst-tools rendered"
        pwa = " && myst-tools pwa"
        for key in ("build", "check", "deploy"):
            if not result[key].endswith(pwa):
                raise ValueError(f"Expected the standard PWA installer after {key}")
            result[key] = result[key].removesuffix(pwa) + verify + pwa
    if "execution" in profile["capabilities"]:
        flags = " --execute --execute-parallel 4"
        result["build"] = result["build"].replace("--html", "--html" + flags + " --strict")
        for key in ("check", "deploy"):
            result[key] = result[key].replace("--html", "--html" + flags)
    if "export" in profile.get("media", []):
        result["deploy"] = (
            "node scripts/export-metadata.mjs prepare && "
            "npm run verify && myst build --html --check-links && myst-tools pwa"
        )
    if profile.get("workflows", {}).get("deploy", {}).get("setup-typst"):
        result["deploy"] = "npm run verify && bash scripts/deploy-site.sh"
        result["build"] = result["build"].replace(" && myst-tools pwa", " && npm run copy-exports && myst-tools pwa")
    if profile.get("printBackend") == "xelatex":
        result["deploy"] = "npm run build:pdf && myst clean --site --html --yes && " + result["deploy"]
    if "keyboard" in profile["capabilities"]:
        for key in ("build", "check", "deploy"):
            result[key] += " && node scripts/keyboard.mjs"
    return result


BASE_CONFIG = "node_modules/@quadriviumpress/myst-tools/myst.base.yml"


def extend(base, config):
    """Combine configurations as MyST does. Mappings merge and lists are replaced."""
    result = dict(base)
    for key, value in config.items():
        inherited = result.get(key)
        result[key] = extend(inherited, value) if isinstance(inherited, dict) and isinstance(value, dict) else value
    return result


def navigation_errors(project, site):
    errors = []
    nav = site.get("nav", [])
    if nav[:2] != [{"title": "Book catalogue", "url": "https://quadriviumpress.github.io/"},
                   {"title": "Sources & Attribution", "url": "/sources"}]:
        errors.append("myst.yml start site.nav with Book catalogue and Sources & Attribution (/sources)")
    if "logo_url" in site.get("options", {}):
        errors.append("myst.yml omit logo_url so home follows BASE_URL")
    sources = [page for page in project["toc"] if page.get("file") == "SOURCES.md"]
    if len(sources) != 1 or sources[0].get("searchable") is not False:
        errors.append("myst.yml include SOURCES.md once with searchable: false")
    return errors


def transition_review(book, base, changes, nav_errors):
    """Only an exact reviewed set can downgrade pending changes to review."""
    release = base.get("transition")
    if not release:
        return None
    previous = release["previous"].get(book.name, {})
    pending = set(changes)
    if nav_errors:
        pending.update(("myst.yml", "scripts/site-check.json", "SOURCES.md"))
    if not pending or pending != previous.keys():
        return None
    for path, digest in previous.items():
        if hashlib.sha256((book / path).read_bytes()).hexdigest() != digest:
            return None
    due = date.fromisoformat(release["reviewDate"])
    if date.today() > due:
        return None  # An expired transition no longer covers pending changes.
    status = "review by"
    return (f"Pending {release['from']} -> {base['version']} ({release['owner']}, "
            f"{status} {due}): {', '.join(sorted(pending))}")
