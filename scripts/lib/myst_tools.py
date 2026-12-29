"""Render the offline files each book copies from the MyST starter."""

WORKER = "pwa/service-worker.js"
OFFLINE = "pwa/offline.html"
TOOLS = (WORKER, OFFLINE)


def render_tool(path, source, base, profile):
    if path == OFFLINE and "themeColor" in profile:
        source = source.replace(base["themeColor"], profile["themeColor"])
    return source
