#!/usr/bin/env python3
"""Read-only inventory of the active MyST books in the local fleet checkout.

Usage: python3 scripts/audit-myst-fleet.py [--root WORKSPACE] [--json] [--book NAME]
The output is evidence for editorial review, not a substitute for reading pages.
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path


CONTENT_DIRS = ("chapters", "content", "experiments", "front", "back", "appendices")
TOC_FILE = re.compile(r"(?m)^\s*-?\s*file:\s*['\"]?([^'\"\n#]+?)['\"]?\s*$")
FIGURE_OPEN = re.compile(r"^\s*(`{3,}|:{3,})\{figure\}\s+(\S+)")
MARKDOWN_IMAGE = re.compile(r"!\[((?:[^\[\]]|\[[^\]]*\])*)\]\(([^)]+)\)")
HTML_IMAGE = re.compile(r"<img\b[^>]*>", re.IGNORECASE)
WORD = re.compile(r"\b[\w]+(?:[’'-][\w]+)*\b", re.UNICODE)
DIRECTIVE = re.compile(r"^\s*(?:`{3,}|:{3,})\{([\w:-]+)\}\s*(.*)$")
ROLES = ("exercise", "solution", "prf:example", "note", "important", "tip", "warning")
PLACEHOLDER = re.compile(
    r"image|fig(?:ure|\.)?(?: [\d.]+[a-z]?)?|image of the figure|chapter opening illustration|"
    r"illustration from the original text|figure [\d.]+ from the source textbook", re.I
)
# Alternative text is read aloud as plain text, so links, tags and LaTeX survive as noise.
# A closing $ follows a non-space and precedes a non-digit, which leaves prices alone.
RAW_MARKUP = re.compile(
    r"\]\((?:#|/|\.|\w+:)|https?://|</?(?:a|b|br|em|i|p|span|strong|su[bp]|u)\b[^<>=]*(?:=[^<>]*)?>|"
    r"\\[A-Za-z]{2,}|[_^]\{|"
    r"\$[^$\\_^]*[\\_^][^$]*\$|\$(?!\s)[^$]*(?<!\s)\$(?!\d)"
)
# Findings for an editor. Everything else fails the drift check.
REVIEW_KINDS = {"figure-weak-alt", "image-weak-alt", "figure-caption-fragment"}
# Count pages with recognizable structures. A page can use several formats.
ELEMENTS = {
    "objectives": r"(?:learning )?(?:objectives?|goals?)$|chapter checklist$",
    "examples": r"(?:worked |sample )?examples?\b|sample problem\b",
    "exercises": r"(?:(?:practice|conceptual|review|skill building|concept review) )?(?:problems?|exercises?)\b|(?:pre|post)-?lab\b|(?:practice|check your understanding|test yourself)$",
    "solutions": r"(?:solutions?|answers?)\b",
    "summaries": r"(?:(?:chapter |executive )?summary|key takeaways?|in summary|big ideas|upshot)\b",
}
DIRECTIVE_ELEMENTS = {"exercise": "exercises", "solution": "solutions", "prf:example": "examples"}


def weak_alt(alt: str) -> bool:
    return alt.endswith(("...", "…")) or bool(PLACEHOLDER.fullmatch(alt) or RAW_MARKUP.search(alt))


def caption_fragment(caption: str) -> bool:
    """A caption that starts in mid-sentence was probably split from the prose by an import."""
    return bool(re.match(r"(?!e\.g\.|i\.e\.|pH\b|p[- ])[a-z]{2,}\b", caption)) and len(caption.split()) > 4


def named_element(line: str, directive: re.Match | None) -> str | None:
    if directive:
        kind, title = directive.groups()
        if kind in DIRECTIVE_ELEMENTS:
            return DIRECTIVE_ELEMENTS[kind]
        if kind not in {"admonition", "note", "important", "tip", "dropdown"}:
            return None
    # Some CNXML imports nest the question and answer inside a practice block.
    elif match := re.fullmatch(r"\s*(?:>\s*)+\*\*([^*]+)\*\*\s*", line):
        title = match[1]
    elif match := re.match(r"^\s*(?:#{1,6}\s+|\*\*)(.+)", line):
        title = match[1]
    else:
        return None
    if suffix := re.search(r"\((Exercises|Summary)\)$", title, re.I):
        title = suffix[1]
    title = re.sub(r"^\d+[.\d]*[:.)]?\s+", "", title).strip(" *:")
    return next((key for key, pattern in ELEMENTS.items() if re.match(pattern, title, re.I)), None)


def toc_paths(config: str) -> list[str]:
    # MyST's TOC uses `file` entries; keep order and exclude external URLs.
    return list(dict.fromkeys(
        match.group(1).strip() for match in TOC_FILE.finditer(config)
        if match.group(1).strip().endswith((".md", ".myst", ".ipynb"))
    ))


def inspect_page(path: Path, root: Path) -> dict:
    lines = path.read_text(encoding="utf-8").splitlines()
    findings: list[dict] = []
    roles: dict[str, int] = {}
    elements = set()
    quick_reviews = 0
    chapter_checks = 0
    guided_tasks = 0
    exercises = []
    solutions = []
    in_figure = False
    figure_fence = ""
    figure_line = 0
    figure_alt = False
    literal = None
    directive_fences = []
    for number, line in enumerate(lines, 1):
        if literal:
            if re.fullmatch(rf"\s*{literal[0]}{{{len(literal)},}}\s*", line):
                literal = None
            continue
        directive = DIRECTIVE.match(line)
        if block := re.match(r"^\s*(`{3,}|~{3,}|:{3,})(.*)$", line):
            fence, rest = block.groups()
            if directive and directive[1] in {"code", "code-block", "code-cell", "literalinclude"}:
                literal = fence
                continue
            if fence[0] != ":":
                if directive:
                    directive_fences.append(fence)
                elif not rest.strip() and directive_fences and directive_fences[-1] == fence:
                    directive_fences.pop()
                else:
                    literal = fence
                    continue
        if directive and directive[1] in {"admonition", "tip"} and number < len(lines):
            if option := re.match(r"^\s*:class:\s*(.+)", lines[number]):
                classes = set(option[1].split())
                if directive[1] == "tip" and "qp-chapter" in classes:
                    guided_tasks += 1
                elif {"dropdown", "qp-review"} <= classes:
                    if "qp-chapter" in classes:
                        chapter_checks += 1
                    else:
                        quick_reviews += 1
        if element := named_element(line, directive):
            elements.add(element)
        if directive and directive[1] in ROLES:
            role, argument = directive.groups()
            roles[role] = roles.get(role, 0) + 1
            if role in ("exercise", "solution"):
                options = {}
                for index in range(number, len(lines)):
                    option = re.match(r"^\s*:([\w-]+):\s*(.*)$", lines[index])
                    if not option:
                        break
                    options[option[1]] = option[2].strip()
                if role == "exercise" and (label := options.get("label") or options.get("name")):
                    exercises.append(label)
                elif role == "solution":
                    solutions.append({"line": number, "target": argument.strip(),
                                      "dropdown": "dropdown" in options.get("class", "").split()})
        if not in_figure:
            match = FIGURE_OPEN.match(line)
            if match:
                in_figure = True
                figure_fence = match.group(1)
                figure_line = number
                figure_alt = False
        elif line.strip() == figure_fence:
            if not figure_alt:
                findings.append({"line": figure_line, "kind": "figure-missing-alt"})
            caption = next((text.strip() for text in lines[figure_line:number - 1]
                            if text.strip() and not re.match(r"^\s*:[\w-]+:", text)), "")
            if caption_fragment(caption):
                findings.append({"line": figure_line, "kind": "figure-caption-fragment"})
            in_figure = False
        elif match := re.match(r"^\s*:alt:\s*(\S.*)", line):
            figure_alt = True
            alt = match.group(1).strip()
            if weak_alt(alt):
                findings.append({"line": number, "kind": "figure-weak-alt"})
        for match in MARKDOWN_IMAGE.finditer(line):
            alt = match.group(1).strip()
            if not alt:
                findings.append({"line": number, "kind": "image-missing-alt"})
            elif weak_alt(alt):
                findings.append({"line": number, "kind": "image-weak-alt"})
        for match in HTML_IMAGE.finditer(line):
            if not re.search(r"\balt\s*=", match.group(0), re.IGNORECASE):
                findings.append({"line": number, "kind": "html-image-missing-alt"})
            elif (alt := re.search(r"\balt\s*=\s*([\"'])(.*?)\1", match.group(0), re.I)) and weak_alt(alt[2].strip()):
                findings.append({"line": number, "kind": "image-weak-alt"})
    if in_figure:
        findings.append({"line": figure_line, "kind": "unclosed-figure"})
    content = "\n".join(lines)
    return {
        "path": str(path.relative_to(root)),
        "lines": len(lines),
        "approx_words": len(WORD.findall(content)),
        "roles": roles,
        "elements": sorted(elements),
        "quick_reviews": quick_reviews,
        "chapter_checks": chapter_checks,
        "guided_tasks": guided_tasks,
        "exercise_labels": exercises,
        "solutions": solutions,
        "findings": findings,
    }


def inspect_book(root: Path, name: str) -> dict:
    book = root / name
    config = (book / "myst.yml").read_text(encoding="utf-8")
    paths = toc_paths(config)
    pages = [inspect_page(book / path, book) for path in paths if (book / path).is_file()]
    labels = {label for page in pages for label in page["exercise_labels"]}
    solutions = [{"path": page["path"], **sol} for page in pages for sol in page["solutions"]]
    missing = [path for path in paths if not (book / path).is_file()]
    source_files = {str(p.relative_to(book)) for directory in CONTENT_DIRS
                    for p in (book / directory).rglob("*.md") if p.is_file()}
    pkg = json.loads((book / "package.json").read_text(encoding="utf-8"))
    scripts = pkg.get("scripts", {})
    capabilities = {
        "pdf": "build:pdf" in scripts or "pdf" in scripts,
        "docx": "build:docx" in scripts or "docx" in scripts,
        "h5p": any(key.startswith("h5p:") for key in scripts),
        "audio": any(key.startswith("audio:") for key in scripts),
        "notation": any(key.startswith("notation:") for key in scripts),
        "execution": "--execute" in scripts.get("check", ""),
    }
    return {
        "book": name,
        "toc_pages": len(paths),
        "existing_pages": len(pages),
        "approx_words": sum(p["approx_words"] for p in pages),
        "missing_toc_files": missing,
        "unlisted_content_files": sorted(source_files.difference(paths)),
        "capabilities": capabilities,
        "roles": {key: sum(p["roles"].get(key, 0) for p in pages)
                  for key in ROLES},
        "quick_reviews": sum(page["quick_reviews"] for page in pages),
        "chapter_checks": sum(page["chapter_checks"] for page in pages),
        "guided_tasks": sum(page["guided_tasks"] for page in pages),
        "element_pages": {key: sum(key in page["elements"] for page in pages) for key in ELEMENTS},
        "solution_review": [{**sol, "linked": sol["target"] in labels} for sol in solutions
                            if sol["target"] not in labels or not sol["dropdown"]],
        "findings": [{"path": p["path"], **finding} for p in pages for finding in p["findings"]],
        "pages": pages,
    }


def review_candidates(books: list[dict], element: str):
    """List chapter sources for editorial review, excluding front and back matter."""
    for book in books:
        for page in book["pages"]:
            path = Path(page["path"])
            if (path.parts[0] in {"chapters", "content", "experiments"}
                    and path.suffix in {".md", ".myst"} and element not in page["elements"]):
                yield f'{book["book"]}/{path}'


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--book", help="Inventory only one active MyST book")
    output = parser.add_mutually_exclusive_group()
    output.add_argument("--missing", choices=ELEMENTS,
                        help="List Markdown teaching pages without a recognized activity for review")
    output.add_argument("--json", action="store_true", help="Print detailed JSON")
    args = parser.parse_args()
    catalog = json.loads((args.root / "bindery/structure/repos.json").read_text(encoding="utf-8"))
    names = [entry["name"] for entry in catalog["repos"] if entry.get("format") == "myst"
             and entry.get("isBook") is True and entry.get("status") == "active"]
    if args.book:
        if args.book not in names:
            parser.error(f"not an active MyST book: {args.book}")
        names = [args.book]
    books = [inspect_book(args.root, name) for name in names]
    if args.missing:
        for path in review_candidates(books, args.missing):
            print(path)
        return
    if args.json:
        print(json.dumps({"books": books}, indent=2))
        return
    print("| Book | Pages | Approx. words | Alt findings | Unlisted files | PDF | DOCX | H5P |")
    print("| --- | ---: | ---: | ---: | ---: | :---: | :---: | :---: |")
    for book in books:
        cap = book["capabilities"]
        print(f"| {book['book']} | {book['existing_pages']}/{book['toc_pages']} | "
              f"{book['approx_words']:,} | {len(book['findings'])} | "
              f"{len(book['unlisted_content_files'])} | "
              f"{'✓' if cap['pdf'] else '—'} | {'✓' if cap['docx'] else '—'} | "
              f"{'✓' if cap['h5p'] else '—'} |")


if __name__ == "__main__":
    main()
