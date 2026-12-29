#!/usr/bin/env python3
"""Convert a MyST LaTeX export to editable Word equations and embedded figures."""

from __future__ import annotations

import argparse
from itertools import count
import re
import shutil
import subprocess
import sys
from pathlib import Path

# Stand-ins for the spacing commands myst-media/export.mjs brackets each exercise
# and solution with. They carry no content, so pandoc can ignore them entirely --
# but it must know their names, or it stops at the first one.
STUB_COMMANDS = (
    "mystexercisestart",
    "mystexerciseend",
    "mystsolutionstart",
    "mystsolutionend",
)

PREAMBLE = "\n".join(
    [
        r"\documentclass{book}",
        r"\usepackage{amsmath}",
        r"\usepackage{amssymb}",
        r"\usepackage{graphicx}",
        r"\usepackage{hyperref}",
        *[rf"\newcommand{{\{name}}}{{}}" for name in STUB_COMMANDS],
        "",
    ]
)


def flatten(master: Path) -> str:
    """Return the title metadata and body of *master* with every ``\\include`` resolved."""
    source = master.read_text(encoding="utf-8")
    start = source.index(r"\begin{document}") + len(r"\begin{document}")
    body = source[start : source.rindex(r"\end{document}")]

    def substitute(match: re.Match[str]) -> str:
        included = master.parent / f"{match.group(1)}.tex"
        return included.read_text(encoding="utf-8")

    # Keep the template's single-line title declarations for Word's title block.
    metadata = re.findall(r"^\\(?:title|author|date)\{.*\}$", source[:start], re.M)
    body = "\n".join([*metadata, r"\begin{document}", body])
    body = re.sub(r"\\include\{([^}]+)\}", substitute, body)
    return expand_acronyms(body, source[:start])


def expand_acronyms(body: str, preamble: str) -> str:
    """Replace acronym commands with the text the PDF prints for them."""
    acronyms = {
        key: (short, full)
        for key, short, full in re.findall(
            r"^\\newacronym\{([^}]+)\}\{([^}]+)\}\{(.+)\}$", preamble, re.M
        )
    }

    def expand(match: re.Match[str]) -> str:
        # An undefined key raises KeyError: better no Word file than a wrong word.
        short, full = acronyms[match[2]]
        return {"short": short, "long": full, "full": f"{full} ({short})"}[match[1]]

    return re.sub(r"\\acr(short|long|full)\{([^}]+)\}", expand, body)


def number_captions(body: str) -> str:
    """Write "Figure 2.8:" into each caption, numbered by chapter as in the PDF."""
    front, boundary, main = body.partition("\n\\mainmatter\n")
    if not boundary:
        return body
    chapter = 0
    floats = {"figure": 0, "table": 0}
    kind = "figure"

    def advance(match: re.Match[str]) -> str:
        nonlocal chapter, kind
        if match[0].startswith(r"\chapter"):
            chapter += 1
            floats.update(figure=0, table=0)
            return match[0]
        if match[1]:
            kind = match[1]
            return match[0]
        floats[kind] += 1
        return rf"{match[0]}\textbf{{{kind.capitalize()} {chapter}.{floats[kind]}:}} "

    pattern = r"^\\chapter\{|\\begin\{(figure|table)\}|\\caption(?:\[[^\]]*\])?\{"
    return front + boundary + re.sub(pattern, advance, main, flags=re.M)


# myst-to-tex turns a Markdown thematic break into this; pandoc's LaTeX reader
# cannot parse the nested braces and aborts. myst-media/export.mjs rewrites the
# break before export, but keep the substitution as a backstop for a .tex that
# was built without that plugin path.
_CENTERLINE_RULE = re.compile(r"\\centerline\{\\rule\{[^}]+\}\{[^}]+\}\}")

# Pandoc's math reader rejects a few macros XeLaTeX accepts. Rewrite them to
# forms that still become OMML in Word, so ``--fail-if-warnings`` does not
# abort a DOCX that is otherwise fine.
_PANDOC_MATH_REPLACEMENTS = (
    (re.compile(r"\{\\rm\s+([a-zA-Z]+)\}"), r"{\\mathrm{\1}}"),
    (re.compile(r"\\text\{\\textdegree\s*C\}"), r"^{\\circ}\\mathrm{C}"),
    (r"\textdegree", r"^{\circ}"),
    (r"\Bigl", r"\bigl"),
    (r"\Bigr", r"\bigr"),
    (r"\biggl", r"\bigl"),
    (r"\biggr", r"\bigr"),
)


def sanitize_for_pandoc(body: str, numbered=True) -> str:
    """Rewrite TeX that XeLaTeX accepts but pandoc's LaTeX reader rejects."""
    body = _CENTERLINE_RULE.sub(r"\\par\\medskip", body)
    for pattern, replacement in _PANDOC_MATH_REPLACEMENTS:
        if isinstance(pattern, re.Pattern):
            body = pattern.sub(replacement, body)
        else:
            body = body.replace(pattern, replacement)
    if not numbered:
        return body
    # Pandoc otherwise treats parts as level one and numbers Chapter 1 as 1.1.
    # A starred chapter keeps each part in the outline without advancing counters.
    parts = count(1)

    def part_heading(match: re.Match[str]) -> str:
        number = next(parts)
        roman = ""
        for value, symbol in ((1000, "M"), (900, "CM"), (500, "D"), (400, "CD"),
                              (100, "C"), (90, "XC"), (50, "L"), (40, "XL"),
                              (10, "X"), (9, "IX"), (5, "V"), (4, "IV"), (1, "I")):
            repetitions, number = divmod(number, value)
            roman += symbol * repetitions
        return rf"\chapter*{{Part {roman} --- {match[1]}}}"

    front, boundary, main = body.partition("\n\\mainmatter\n")
    if boundary:
        front = re.sub(r"^\\(chapter|section)\{", r"\\\1*{", front, flags=re.M)
    body = re.sub(r"^\\part\{(.+)\}$", part_heading, front + boundary + main, flags=re.M)
    return re.sub(r"^\\(subsection|subsubsection)\{", r"\\\1*{", body, flags=re.M)


def rasterize(body: str, tex_dir: Path, out_dir: Path, dpi: int) -> str:
    """Convert every PDF figure the body references to PNG, and repoint it.

    Word has no PDF image support: a ``\\includegraphics{...pdf}`` left alone
    lands as an empty frame. The PDFs are themselves conversions of the
    committed SVGs, so going one step further to PNG costs only resolution,
    which *dpi* sets.
    """
    referenced = sorted(set(re.findall(r"\{(files/[^}]+\.pdf)\}", body)))
    if not referenced:
        return body

    # poppler's pdftoppm before ImageMagick: Ubuntu ships an ImageMagick policy
    # that refuses to read PDF at all (it delegates to Ghostscript), so the
    # ImageMagick path works on a developer's machine and silently produces a
    # figureless Word file on a CI runner. pdftoppm has no such policy, renders
    # onto white, and is faster.
    if shutil.which("pdftoppm"):
        command = lambda src, dst: [
            "pdftoppm", "-png", "-singlefile", "-r", str(dpi), str(src), str(dst.with_suffix("")),
        ]
    elif shutil.which("magick") or shutil.which("convert"):
        magick = shutil.which("magick") or shutil.which("convert")
        command = lambda src, dst: [
            magick, "-density", str(dpi), str(src),
            # PDF figures have a transparent background; Word renders that as
            # black unless it is flattened to white first.
            "-background", "white", "-alpha", "remove", "-alpha", "off", str(dst),
        ]
    else:
        raise RuntimeError(
            "PDF figures require pdftoppm (poppler-utils) or ImageMagick."
        )

    (out_dir / "files").mkdir(parents=True, exist_ok=True)
    print(f"  rasterizing {len(referenced)} figures at {dpi} dpi")
    for relative in referenced:
        target = out_dir / relative.replace(".pdf", ".png")
        # Always regenerate: both source contents and requested DPI may change
        # between exports, even when the output filename stays the same.
        target.parent.mkdir(parents=True, exist_ok=True)
        subprocess.run(command(tex_dir / relative, target), check=True, capture_output=True)
    for relative in referenced:
        body = body.replace("{" + relative + "}", "{" + relative[:-4] + ".png}")
    return body


def main(slug: str, *, notebook=False, numbered=False) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tex-dir",
        type=Path,
        default=Path(f"exports/{slug}_pdf_tex"),
        help="directory holding the MyST LaTeX export (default: %(default)s)",
    )
    parser.add_argument(
        "--master",
        default=f"{slug}.tex",
        help="master .tex file inside --tex-dir (default: %(default)s)",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=Path(f"exports/{slug}.docx"),
        help="Word file to write (default: %(default)s)",
    )
    parser.add_argument(
        "--dpi",
        type=int,
        default=200,
        help="resolution for rasterized figures (default: %(default)s)",
    )
    args = parser.parse_args()
    if args.dpi <= 0:
        parser.error("--dpi must be positive")

    master = args.tex_dir / args.master
    if not master.exists():
        print(f"{master} not found -- run `myst build --tex` first.", file=sys.stderr)
        return 1
    if not shutil.which("pandoc"):
        print("pandoc is not installed; see README.md.", file=sys.stderr)
        return 1

    work = args.tex_dir / "_docx"
    work.mkdir(parents=True, exist_ok=True)

    print(f"Assembling {master} for pandoc")
    body = flatten(master)
    if notebook:
        # Linked thumbnails contain a paragraph break inside the href argument.
        body = re.sub(r"(\\includegraphics\[[^\]]*\]\{[^}]*\})\n[ \t]*\n", r"\1\n", body)
        body = body.replace(r"\part{", r"\chapter*{")
    if numbered:
        body = number_captions(body)
    body = sanitize_for_pandoc(rasterize(body, args.tex_dir, work, args.dpi), numbered)
    flat = work / "flat.tex"
    flat.write_text(PREAMBLE + body + "\n\\end{document}\n", encoding="utf-8")

    args.output.parent.mkdir(parents=True, exist_ok=True)
    print(f"Converting to {args.output}")
    bibliography = (args.tex_dir / "main.bib").resolve()
    result = subprocess.run(
        [
            "pandoc",
            "--from=latex",
            "--to=docx",
            *([] if notebook else ["--fail-if-warnings"]),
            # Pandoc drops LaTeX citations without a citation processor.
            *(["--citeproc", "--bibliography", str(bibliography)] if bibliography.is_file() else []),
            "--toc",
            "--toc-depth=2",
            # Numbered headings, so the Word file's 4.1, 4.2 ... match the PDF's
            # and the website's, which the prose refers to by number.
            "--number-sections",
            # Rasterized figures live in the work directory; the screenshots
            # and photographs, which need no conversion, are still in the export
            # directory. Pandoc silently drops an image it cannot find, so it
            # has to be told about both.
            "--resource-path", f"{work.resolve()}:{args.tex_dir.resolve()}",
            str(flat.name),
            "-o", str(args.output.resolve()),
        ],
        cwd=work,
    )
    if result.returncode:
        return result.returncode

    # Keep custom --output paths and smoke fixtures on the same validation path.
    validation = subprocess.run(["node", str(Path(__file__).with_name("cli.mjs")), "check-docx", str(args.output)])
    if validation.returncode:
        return validation.returncode

    print(f"Wrote {args.output} ({args.output.stat().st_size // 1024} KB)")
    return 0
