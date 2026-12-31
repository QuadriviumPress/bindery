#!/usr/bin/env python3
"""Fix print TeX that XeLaTeX cannot typeset as generated."""
from pathlib import Path
import re
import sys

FIGURE = re.compile(
    r"\\begin\{figure\}(?:\[[^\]]*\])?\s*"
    r"(?:\\centering\s*)?"
    r"(\\includegraphics(?:\[[^\]]*\])?\{[^}]+\})\s*"
    r"(?:\\caption(?:\[[^\]]*\])?\{(.*?)\}\s*)?"
    r"(?:\\label\{([^}]+)\}\s*)?"
    r"\\end\{figure\}",
    re.S,
)
def rewrite_bold_accents(tex: str) -> str:
    """XeLaTeX crashes when \\mathbf wraps a hat or tilde accent."""
    out = []
    i = 0
    token = "\\mathbf{"
    while True:
        start = tex.find(token, i)
        if start < 0:
            out.append(tex[i:])
            break
        j = start + len(token)
        depth = 1
        while j < len(tex) and depth:
            if tex[j] == "{":
                depth += 1
            elif tex[j] == "}":
                depth -= 1
            j += 1
        inner = tex[start + len(token) : j - 1]
        out.append(tex[i:start])
        if any(mark in inner for mark in ("\\hat", "\\tilde", "\\dot", "\\ddot")):
            out.append("\\boldsymbol{" + inner + "}")
        else:
            out.append(tex[start:j])
        i = j
    return "".join(out)


def rewrite_framed(block: str) -> str:
    def repl(match: re.Match) -> str:
        image, caption, label = match.group(1), match.group(2) or "", match.group(3)
        parts = ["\\begin{center}", image, "\\end{center}"]
        if caption:
            parts.append(f"\\noindent\\textbf{{Figure.}} {caption}\\par")
        if label:
            parts.append(f"\\label{{{label}}}")
        return "\n".join(parts)

    return FIGURE.sub(repl, block)


def rewrite_mathit_dots(tex: str) -> str:
    """XeLaTeX crashes on \\mathit{\\dot{\\theta}} and similar Greek dots."""
    return re.sub(r"\\mathit\{\\dot\{(\\?[A-Za-z]+)\}([^{}]*)\}", r"\\dot{\1}\2", tex)


def rewrite_heading_footnotes(tex: str) -> str:
    """Footnotes inside \\paragraph headings break the following list."""
    return re.sub(
        r"\\(paragraph|subparagraph)\{([^{}]*)\\footnote\{([^{}]*)\}\}",
        r"\\\1{\2}",
        tex,
    )


def rewrite(tex: str) -> str:
    tex = tex.replace("−", "-").replace("–", "-")
    tex = re.sub(r"\{\`\`(\\text\{[^}]*\})\"\}", r"\1", tex)
    # MyST emits an unterminated \dots for an ellipsis touching a word.
    # Leave single-letter AMS variants such as \dotsb intact.
    tex = re.sub(r"\\dots(?=[a-zA-Z]{2})", r"\\dots{}", tex)
    tex = rewrite_heading_footnotes(tex)
    tex = rewrite_bold_accents(tex)
    tex = rewrite_mathit_dots(tex)
    out = []
    i = 0
    while True:
        start = tex.find("\\begin{framed}", i)
        if start < 0:
            out.append(tex[i:])
            break
        end = tex.find("\\end{framed}", start)
        if end < 0:
            out.append(tex[i:])
            break
        end += len("\\end{framed}")
        out.append(tex[i:start])
        block = rewrite_framed(tex[start:end])
        # framed boxes cannot break across pages; long examples otherwise
        # emit blank pages until TeX runs out of stack.
        block = block.replace("\\begin{framed}", "\\begin{quote}", 1)
        block = block.replace("\\end{framed}", "\\end{quote}", 1)
        out.append(block)
        i = end
    return "".join(out)


def ensure_cancel(directory: Path) -> None:
    files = list(directory.glob("*.tex"))
    if not any("\\cancel" in path.read_text() for path in files):
        return
    for path in files:
        text = path.read_text()
        if "\\usepackage{amsmath" not in text or "\\usepackage{cancel}" in text:
            continue
        path.write_text(text.replace("\\usepackage{amsmath", "\\usepackage{cancel}\n\\usepackage{amsmath", 1))


def main(directory: Path) -> None:
    changed = 0
    for path in directory.glob("*.tex"):
        text = path.read_text()
        new = rewrite(text)
        if new != text:
            path.write_text(new)
            changed += 1
    ensure_cancel(directory)
    print(f"rewrote print TeX in {changed} files")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
