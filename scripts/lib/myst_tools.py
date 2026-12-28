"""Render the offline files each book copies from the MyST starter."""
import re

WORKER = "pwa/service-worker.js"
OFFLINE = "pwa/offline.html"
TOOLS = (WORKER, OFFLINE)


def render_tool(path, source, base, profile):
    if path == OFFLINE and "themeColor" in profile:
        source = source.replace(base["themeColor"], profile["themeColor"])
    if path == WORKER:
        if "cacheSlug" in profile:
            source = re.sub(r"^const bookSlug = .*;$", f"const bookSlug = '{profile['cacheSlug']}';",
                            source, flags=re.M)
        if "cacheVersion" in profile:
            source = source.replace("const VERSION = 'v1';", f"const VERSION = '{profile['cacheVersion']}';")
    return source
