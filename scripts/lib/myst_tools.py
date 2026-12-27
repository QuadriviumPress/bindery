"""Render standalone book tools from the reviewed MyST starter files."""
import re

PWA = "scripts/setup-pwa.mjs"
WORKER = "pwa/service-worker.js"
OFFLINE = "pwa/offline.html"
VERIFY = "scripts/verify-myst.mjs"
TOOLS = (PWA, WORKER, OFFLINE, VERIFY)


def render_tool(path, source, base, profile):
    if path in (PWA, OFFLINE) and "themeColor" in profile:
        source = source.replace(base["themeColor"], profile["themeColor"])
    if path == PWA and "h5p" in profile["capabilities"]:
        source = source.replace("const h5p = false;", "const h5p = true;")
    if path == WORKER:
        if "cacheSlug" in profile:
            source = re.sub(r"^const bookSlug = .*;$", f"const bookSlug = '{profile['cacheSlug']}';",
                            source, flags=re.M)
        if "cacheVersion" in profile:
            source = source.replace("const VERSION = 'v1';", f"const VERSION = '{profile['cacheVersion']}';")
    if path == VERIFY and "customPwa" in profile:
        source = source.replace("import YAML from 'yaml'", "import * as YAML from 'js-yaml'").replace("YAML.parse(", "YAML.load(")
        source = source.replace("scripts/setup-pwa.mjs", "scripts/build/install-pwa-assets.js")
    return source
