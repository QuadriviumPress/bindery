"""Shared command composition and narrowly scoped release transitions."""
from datetime import date
import hashlib


def commands(base, profile):
    result = base["commands"].copy()
    if "rendered" in profile["capabilities"]:
        verify = " && python3 scripts/verify_rendered.py"
        pwa = " && myst-tools pwa"
        if not result["build"].endswith(pwa):
            raise ValueError("Expected the standard PWA installer after build")
        result["build"] = result["build"].removesuffix(pwa) + verify + pwa
        result["check"] += verify + (pwa if profile["checkPwa"] else "")
    if "execution" in profile["capabilities"]:
        flags = " --execute --execute-parallel 4"
        result["build"] = result["build"].replace("--html", "--html" + flags + " --strict")
        result["check"] = result["check"].replace("--html", "--html" + flags) + " && myst-tools pwa"
    if wrapper := profile.get("mystWrapper"):
        result = {key: cmd.replace("myst ", f"node {wrapper} ") for key, cmd in result.items()}
    if hooks := profile.get("afterHtml"):
        steps = "".join(f" && npm run {hook}" for hook in hooks)
        result["build"] = result["build"].replace("--html", "--html" + steps)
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
    status = "OVERDUE" if date.today() > due else "review by"
    return (f"Pending {release['from']} -> {base['version']} ({release['owner']}, "
            f"{status} {due}): {', '.join(sorted(pending))}")
