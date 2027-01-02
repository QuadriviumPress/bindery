"""Shared MyST commands, configuration and navigation rules."""


def commands(base, profile):
    result = base["commands"].copy()
    caps = profile["capabilities"]
    if "export" in profile.get("media", []):
        slug = profile["exports"]["name"]
        result["deploy"] = f"myst-tools export-metadata prepare {slug} && npm run verify && myst-tools site --check-links"
    if profile.get("printBackend") == "typst":
        result["deploy"] = "npm run verify && bash scripts/deploy-site.sh && npx myst-tools check-site"
        result["build"] += " --copy-exports"
    if profile.get("chapterValidation"):
        # verify already runs the strict HTML build for both diagnostics.
        result["check"] = "npm run verify && myst-tools pwa && myst-tools check-site"
    if profile.get("chapterPdfs"):
        result["build:chapters"] = "python3 node_modules/@quadriviumpress/myst-tools/chapter_pdfs.py"
        result["deploy"] = "npm run build:chapters -- --if-available && " + result["deploy"]
    if profile.get("printBackend") == "xelatex":
        result["deploy"] = "npm run build:pdf && myst clean --site --html --yes && " + result["deploy"]
    if "execution" in caps:
        result["build"] += " --strict"
    for key in ("build", "check", "deploy"):
        if "execution" in caps:
            result[key] += " --execute"
        if "rendered" in caps:
            result[key] += " --rendered"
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
