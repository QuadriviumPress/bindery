"""Assemble MyST Markdown from cached LibreTexts HTML."""

from __future__ import annotations

import json
import os
import re
import sys
import time
import urllib.request
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import BUILD, HTML_CACHE, IMAGES, OUTLINE, ROOT, USER_AGENT
from html_to_myst import HtmlToMyst, slugify

SECTION_NUM_RE = re.compile(r"^(\d+\.[0-9A-Za-z]+)\s*:")


def section_number(title: str) -> str | None:
    """"5.2: Euler's Differential Equation" -> "5.2"."""
    m = SECTION_NUM_RE.match(title.strip())
    return m.group(1) if m else None

FRONT_SKIP = {
    "titlepage",
    "infopage",
    "table-of-contents",
    "tableofcontents",
    "licensing",
}
BACK_SKIP = {"index", "detailed-licensing"}


def load_outline() -> dict:
    with open(OUTLINE, encoding="utf-8") as fh:
        return json.load(fh)


def read_cache(name: str) -> str:
    path = Path(HTML_CACHE) / name
    return path.read_text(encoding="utf-8")


def download_images(pending: list[tuple[str, Path]]) -> None:
    Path(IMAGES).mkdir(parents=True, exist_ok=True)
    seen = set()
    for url, dest in pending:
        if str(dest) in seen:
            continue
        seen.add(str(dest))
        if dest.exists() and dest.stat().st_size > 0:
            continue
        print(f"  img {dest.name}", flush=True)
        req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
        try:
            with urllib.request.urlopen(req, timeout=90) as resp:
                dest.write_bytes(resp.read())
        except Exception as exc:  # noqa: BLE001
            print(f"  ! failed {url}: {exc}", flush=True)
        time.sleep(0.15)


def front_matter(title: str, short: str, label: str) -> str:
    return (
        f"---\n"
        f'title: "{title}"\n'
        f'short_title: "{short}"\n'
        f"label: {label}\n"
        f"---\n\n"
    )


def should_skip_front(title: str) -> bool:
    s = slugify(title)
    return any(k in s for k in FRONT_SKIP)


def should_skip_back(title: str) -> bool:
    s = slugify(title)
    return any(k in s for k in BACK_SKIP)


def convert_section(
    section: dict,
    *,
    chapter_num: str | None,
    image_map: dict,
    heading_level: int = 2,
) -> tuple[str, list]:
    html = read_cache(section["cache"])
    conv = HtmlToMyst(
        page_url=section["url"],
        chapter_num=chapter_num,
        section_num=section_number(section["title"]),
        image_dir=Path(IMAGES),
        image_url_prefix="../images",
        image_map=image_map,
    )
    body = conv.convert(html, heading_level=heading_level)
    title = section["title"]
    # Prefer a clean heading from the LibreTexts title
    heading = "#" * heading_level + f" {title}"
    # Drop duplicate H1/H2 if converter already emitted the same title
    lines = body.splitlines()
    if lines and re.match(r"^#{1,6}\s+", lines[0]):
        first = re.sub(r"^#{1,6}\s+", "", lines[0]).strip()
        if slugify(first) == slugify(title) or first.lower() in title.lower():
            body = "\n".join(lines[1:]).lstrip()
    return f"{heading}\n\n{body}".rstrip() + "\n", conv.pending_downloads


def write_front(sections: list, image_map: dict) -> list:
    pending: list = []
    Path(ROOT, "front").mkdir(exist_ok=True)
    for sec in sections:
        if should_skip_front(sec["title"]):
            print(f"skip front {sec['title']}")
            continue
        slug = slugify(sec["title"])
        # normalize known names
        if "preface" in slug:
            slug = "preface"
        elif "prologue" in slug:
            slug = "prologue"
        text, pend = convert_section(
            sec, chapter_num=None, image_map=image_map, heading_level=2
        )
        pending.extend(pend)
        body = front_matter(sec["title"], sec["title"], slug) + f"# {sec['title']}\n\n"
        # remove the duplicate H2 we added
        text = re.sub(rf"^##\s+{re.escape(sec['title'])}\s*\n+", "", text)
        out = Path(ROOT) / "front" / f"{slug}.md"
        out.write_text(body + text, encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")
    return pending


def as_glossary(text: str) -> str:
    """Turn a converted glossary table or definition list into a MyST glossary."""
    if "{glossary}" in text:
        return text
    entries = []
    for line in text.splitlines():
        if line.startswith("| ") and not line.startswith("| ---") and "Word" not in line:
            cells = [cell.strip() for cell in line.strip("|").split("|")]
            if len(cells) >= 2 and cells[0]:
                entries.append((cells[0], cells[1]))
    if not entries:
        current, body = None, []
        for line in text.splitlines():
            match = re.match(r"\*\*(.+?)\*\*", line)
            if match:
                if current:
                    entries.append((current, " ".join(body).strip()))
                current, body = match.group(1).strip(), []
            elif current and line.startswith(": "):
                body.append(line[2:].strip())
            elif current and line.strip():
                body.append(line.strip())
        if current:
            entries.append((current, " ".join(body).strip()))
    if not entries:
        return text
    lines = [":::{glossary}"]
    for term, definition in entries:
        key = re.sub(r"\s+\$.*$", "", term).strip().lower()
        lines += [key, f": {definition}", ""]
    lines.append(":::")
    return "\n".join(lines) + "\n"


def write_back(sections: list, image_map: dict) -> list:
    pending: list = []
    Path(ROOT, "back").mkdir(exist_ok=True)
    for sec in sections:
        if should_skip_back(sec["title"]):
            print(f"skip back {sec['title']}")
            continue
        slug = slugify(sec["title"])
        if "epilogue" in slug:
            slug = "epilogue"
        elif "glossary" in slug:
            slug = "glossary"
        text, pend = convert_section(
            sec, chapter_num=None, image_map=image_map, heading_level=2
        )
        pending.extend(pend)
        body = front_matter(sec["title"], sec["title"], slug) + f"# {sec['title']}\n\n"
        text = re.sub(rf"^##\s+{re.escape(sec['title'])}\s*\n+", "", text)
        if slug == "glossary":
            text = as_glossary(text)
        out = Path(ROOT) / "back" / f"{slug}.md"
        out.write_text(body + text, encoding="utf-8")
        print(f"wrote {out.relative_to(ROOT)}")
    return pending


def quick_review(index: Path) -> str:
    """Keep the locally authored review when regenerating the home page."""
    if not index.exists():
        return ""
    text = index.read_text(encoding="utf-8")
    section = re.search(r"^## Quick review\n.*?(?=^## |\Z)", text, re.M | re.S)
    return section[0].rstrip() + "\n\n" if section else ""
