#!/usr/bin/env python3
"""Build a small real PDF/Word fixture and inspect the delivered content."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import zipfile
import xml.etree.ElementTree as ET


def main(root, *, extended=False, wrapper=False):
    for tool in ("xelatex", "latexmk", "pandoc", "pdftoppm", "pdftotext"):
        if not shutil.which(tool):
            raise SystemExit(f"Export smoke test requires {tool}; see README.md's print toolchain.")
    with tempfile.TemporaryDirectory(prefix="myst-export-") as directory:
        work = Path(directory)
        shutil.copytree(root / "templates", work / "templates")
        shutil.copytree(root / "node_modules/@quadriviumpress/myst-media", work / "node_modules/@quadriviumpress/myst-media")
        shutil.copy(root / "tests/fixtures/exports/chapter.md", work / "chapter.md")
        if extended:
            (work / "preface.md").write_text(r"""---
title: Preface
---

## Getting started

```{raw:latex}
\mainmatter
```
""")
            (work / "fixture.bib").write_text(
                "@book{fixture, author={Smith, Jane}, title={ReferenceSentinel}, year={2024}, publisher={Press}}"
            )
        (work / "images").mkdir()
        shutil.copy(root / ("images/social-card.png" if wrapper else "images/simulation-placeholder.png"), work / "images")
        (work / "plot.tex").write_text(
            r"\documentclass{article}\pagestyle{empty}\begin{document}\rule{4cm}{2pt}\end{document}"
        )
        subprocess.run(["xelatex", "-interaction=nonstopmode", "-halt-on-error", "plot.tex"], cwd=work, check=True, stdout=subprocess.DEVNULL)
        shutil.copy(root / "tests/fixtures/exports/myst.yml", work / "myst.yml")
        launcher = ["node", str(root / "scripts/run-myst.mjs")] if wrapper else [str(root / "node_modules/.bin/myst")]
        for edition in ("student", "full"):
            env = {**os.environ, "MYST_PRINT": edition, "MYST_SITE_URL": ""}
            subprocess.run([*launcher, "build", "--tex"], cwd=work, env=env, check=True)
            text = subprocess.check_output(["pdftotext", str(work / "exports/smoke.pdf"), "-"], text=True)
            if extended:
                assert "2026" in text.split("\f")[0] and "[object Object]" not in text
                assert "0.1 Getting started" not in text
                assert "1.1 Equations and figures" in text
                assert "DefinitionSentinel" in text, "Missing glossary entry"
                assert "ReferenceSentinel" in text, "Missing bibliography entry"
            assert "ExerciseSentinel" in text, "PDF lost the exercise"
            assert ("SolutionSentinel" in text) == (edition == "full"), f"Wrong solution visibility in {edition} PDF"
            assert "Simulation fallback caption" in text, "PDF lost simulation caption"
        masters = list((work / "exports").glob("**/smoke.tex"))
        assert len(masters) == 1, f"Expected one master TeX file, found {masters}"
        output = work / "smoke.docx"
        subprocess.run(["python3", str(root / "scripts/tex-to-docx.py"), "--tex-dir", str(masters[0].parent), "--master", "smoke.tex", "--output", str(output)], check=True)
        with zipfile.ZipFile(output) as archive:
            document = ET.fromstring(archive.read("word/document.xml"))
            ns = {"m": "http://schemas.openxmlformats.org/officeDocument/2006/math", "w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
            assert len(document.findall(".//m:oMath", ns)) >= 2, "Word lost native equations"
            assert document.find(".//m:f", ns) is not None, "Word fraction is not native OMML"
            assert len(document.findall(".//w:drawing", ns)) >= 3, "Word lost figures"
            if extended:
                headings = {}
                for paragraph in document.findall(".//w:p", ns):
                    style = paragraph.find("w:pPr/w:pStyle", ns)
                    if style is not None:
                        name = style.get(f"{{{ns['w']}}}val")
                        headings.setdefault(name, []).append("".join(t.text or "" for t in paragraph.findall(".//w:t", ns)))
                assert "Export test book" in headings["Title"]
                assert "Preface" in headings["Heading1"]
                assert "1Export regression fixture" in headings["Heading1"]
                assert "1.1Equations and figures" in headings["Heading2"]
            text = "".join(document.itertext())
            if extended:
                assert "DefinitionSentinel" in text, "Missing glossary entry"
                assert "ReferenceSentinel" in text, "Missing bibliography entry"
                assert "Figure 1.1: Rasterized PDF figure" in text, "Word caption lost its number"
                assert "AbbreviationSentinel ABC" in text, "Word lost the case of an abbreviation"
            assert "ExerciseSentinel" in text and "SolutionSentinel" in text, "Word lost exercise or solution"
            assert len([name for name in archive.namelist() if name.startswith("word/media/")]) >= 2, "Word images were not embedded"
        print("Export smoke test passed: student/full PDFs and Word equations, figures, and solutions.")
