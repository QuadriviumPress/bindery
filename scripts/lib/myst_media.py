"""Profile-selected media assets shared by the books and the sync planner."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / "packages/myst-media"
START = "/* Bindery media styles */"
END = "/* End Bindery media styles */"


def assets(profile):
    if "h5p" in profile.get("media", []):
        return {f"h5p/{name}": ROOT / "h5p" / name for name in ("embed.html", "overrides.css")}
    return {}


def styles(profile, text):
    if not profile.get("media"):
        return text
    if text.count(START) != 1 or text.count(END) != 1 or text.index(START) > text.index(END):
        raise ValueError("Expected one Bindery media styles block")
    parts = [START]
    for name in profile["media"]:
        if name != "export":
            parts.append((ROOT / "styles" / f"{name}.css").read_text().rstrip())
    parts.append(END)
    return text.partition(START)[0] + "\n\n".join(parts) + text.partition(END)[2]
