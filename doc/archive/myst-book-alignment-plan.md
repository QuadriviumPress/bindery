# Reader navigation in MyST books

Applied locally on 27 December 2026 across all 21 active MyST books. The
three priorities cover where to begin, how to practice and how to return
to review material. Keep the original section titles, exercise numbers and
answer visibility. Link to existing content only.

## 1. Give readers a starting point

Each home page has a **Start reading** section. Offer a direct route to the
first lesson. Keep the preface, prerequisites and alternative paths where
they help readers choose. For the laboratory manual, put safety and preparation
before the first experiment.

The Physics of Waves, Engineering Thermodynamics and Variational Principles
now keep local preview commands in their READMEs. The first and last of
these also generate their home pages from `scripts/build_book.py`.

## 2. Explain how to practice

Describe what readers will actually find. Beginning Statistics has selected
answers, Second-Year Dynamics has a solutions appendix and the laboratory
manual keeps assessed answers in instructor notes. In Quantum Computing for
the Quantum Curious, the first activity leads to a worksheet in chapter 10.
The questions at the end of chapter 1 invite discussion.

## 3. Link to review and practice

| Book or group | Destinations |
|---|---|
| Atomic Physics for Everyone, Principles of Mechanics, Engineering Thermodynamics | Numbered problems |
| The Physics of Waves | Chapter checklist and problems |
| University Physics I, Second-Year Dynamics, Variational Principles | Existing summaries, examples and problem or exercise sets where present |
| Energy and Human Ambitions | Upshot and Problems in all 20 chapters |
| Beginning Statistics | Exercise sets identified by section number |
| General Chemistry | Application problems |
| General, Organic, and Biological Chemistry | Chapter summary and additional exercises |
| Introductory Chemistry | Chapter practice, section takeaways and exercises |
| Modern Classical Mechanics | Paired activity and notes notebooks, plus the homework list |
| Modern Physics, Physics of Music | Summary, comprehension checks, conceptual questions and problems |
| Modern Physics Laboratory | Pre-lab, procedure, analysis and post-lab questions |
| Open Music Theory, Understanding Music Theory | Existing examples, practice, review and further study where present |
| Optics | Chapter summaries where present and separate problem pages |
| Quantum Computing for the Quantum Curious | Big Ideas, activities and comprehension checks |
| Quantum Mechanics | Summary and exercises |

## Verification and maintenance

The [drift audit](../myst-drift.md) found 723 of 723 listed pages across the
21 books, excluding the starter. All 21 production checks passed. The local
HTML review matched 856 internal links on added or edited lines across 417
pages to rendered destinations. This count includes links retained on
rewritten lines. Keyboard checks sampled a starting link and a practice or
review link in every book at 320 and 1280 pixels.

- Keep generated edits in the importer or conversion step. Ten conversion
  scripts now preserve review links. Beginning Statistics also checks the
  generated Markdown hashes in its manifest.
- Reuse existing section labels. For callouts, verify the destination in
  built HTML. The current theme accepts a label before an admonition but
  omits its HTML ID. Introductory Chemistry and The Physics of Waves use a
  labeled Review heading immediately above the callout.
- Use MyST blocks tagged `no-pdf` for web shortcuts in books with print
  exports. Inspect the rendered output when changing block boundaries.
- Run `BASE_URL=/BOOK npm run check` in the book and
  `python3 scripts/myst_drift.py --book BOOK --ci` in Bindery, replacing
  BOOK with the repository name. Test Enter, Back and fragment scrolling
  with the sidebar closed. Check that answers retain their original visibility.

## Print checks

The six full-book PDFs passed structural checks in temporary builds. The
four Word books derived from TeX and the eleven standalone Optics Word
chapters omit the web shortcuts. Optics uses a separate `no-docx` tag and
a project transform for its `--docx` build because the Word renderer ignores
`no-pdf`.

Modern Classical Mechanics reported LaTeX errors at 26 linked video thumbnails
until 29 December 2026. MyST puts a paragraph break inside the link text, which
LaTeX rejects. The book's PDF template now removes it. The export has no LaTeX
errors, and all 26 thumbnails link to their videos.
