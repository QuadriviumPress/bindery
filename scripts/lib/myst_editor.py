"""Advisory editorial review. Leave literal blocks and Markdown hard breaks alone."""

import json
import re
import subprocess
from pathlib import Path

CONFIG = Path(__file__).resolve().parents[2] / "config/myst"


def review(text, terms):
    issues = []
    lines = text.splitlines(keepends=True)
    fence = None
    words = []
    last = 0
    numbers = {}
    for i, line in enumerate(lines):
        if fence:
            if re.fullmatch(r"\s*" + fence[0] + "{" + str(len(fence)) + r",}\s*", line):
                fence = None
            continue
        if m := re.match(r"\s*(" + "\x60" + r"{3,}|~{3,})", line):
            fence = m[1]
            continue
        if line.startswith(("    ", "\t")):
            continue

        def warn(msg):
            issues.append(f"{i + 1}: {msg}")

        if re.fullmatch(r"[ \t]+(?:\r?\n)?", line):
            warn("Whitespace on blank line")
            lines[i] = line.lstrip(" \t")
        if m := re.match(r"^(#+) ", line):
            if last and len(m[1]) > last + 1:
                warn("Skipped heading level")
            last = len(m[1])
        if m := re.match(r"^#+ (Exercise|Solution) (\d+)\b(?!\.)", line):
            if m[1] in numbers and int(m[2]) != numbers[m[1]] + 1:
                warn("Check numbering")
            numbers[m[1]] = int(m[2])
        if re.search(r"!\[\]\(", line):
            warn("Check missing image description")
        if re.search(r"\\(?:ref|eqref|cite)\{", line):
            warn("Check raw TeX reference")
        if re.search(r"\b([A-Za-z]{2,}) +\1\b", line, re.I):
            warn("Repeated word")
        for term, preferred in terms.items():
            if term in line:
                warn(f"Review {term} against {preferred}")
        words.extend(
            re.findall(
                r"\b[A-Za-z]{3,}\b",
                re.sub(r"https?://\S+|\$.*?\$|\x60.*?\x60", "", line),
            )
        )
    return "".join(lines), issues, words


def editorial(book, a, files):
    settings = json.loads((CONFIG / "editor.json").read_text())
    local = book / "scripts/editor.json"
    if local.exists():
        extra = json.loads(local.read_text())
        settings["words"] += extra.get("words", [])
        settings["terms"].update(extra.get("terms", {}))
    issues = []
    words = set()
    modified = []
    for name in files:
        path = book / name
        if (
            path.suffix != ".md"
            or path.is_symlink()
            or not path.is_file()
            or not path.resolve().is_relative_to(book)
        ):
            continue
        text = path.read_bytes().decode()
        clean, notes, tokens = review(text, settings["terms"])
        issues.extend(name + ":" + n for n in notes)
        words.update(tokens)
        if clean != text and a.action == "fix":
            modified.append(name)
            if not a.dry_run:
                path.write_bytes(clean.encode())
    if a.spell and not a.dry_run:
        result = subprocess.run(
            ["hunspell", "-d", "en_US", "-l"],
            input="\n".join(sorted(words)),
            text=True,
            capture_output=True,
            check=True,
        )
        issues.extend(
            "Spelling: " + w
            for w in sorted(set(result.stdout.split()) - set(settings["words"]))
        )
    return dict(book=book.name, review=issues, fixes=modified)
