# MyST inventory v1.6.0

Local source snapshot. Review counts include harmless file differences. Alt findings are candidates for editorial inspection. Builds were not measured.

| Book | Pages | Alt | Errors | Review | Migrations | Capabilities |
|---|---:|---:|---:|---:|---:|---|
| opiniatedMystmdBookTemplate | 4/4 | 0 | 0 | 0 | 0 | pwa |
| atomicPhysicsForEveryone | 15/15 | 0 | 0 | 0 | 0 | pwa |
| beginningStatistics | 21/21 | 0 | 0 | 0 | 0 | pwa, rendered |
| dynamicsTextbook | 28/28 | 0 | 0 | 0 | 0 | pwa |
| energyAndHumanAmbitions | 33/33 | 0 | 0 | 0 | 0 | pwa |
| generalChemistry | 38/38 | 0 | 0 | 0 | 0 | pwa, rendered |
| generalOrganicBiologicalChemistry | 29/29 | 0 | 0 | 0 | 0 | pwa, rendered |
| introductoryChemistry | 118/118 | 0 | 0 | 0 | 0 | pwa |
| modernClassicalMechanics | 38/38 | 0 | 0 | 0 | 0 | docx, execution, pdf, pwa |
| modernPhysics | 19/19 | 0 | 0 | 0 | 0 | animations, docx, h5p, pdf, pwa |
| modernPhysicsLab | 21/21 | 0 | 0 | 0 | 0 | pwa |
| musicTheory | 126/126 | 0 | 0 | 0 | 0 | audio, pwa |
| opticsTextbook | 32/32 | 0 | 0 | 0 | 0 | docx, pdf, pwa |
| physicsOfMusic | 21/21 | 0 | 0 | 0 | 0 | animations, audio, docx, h5p, notation, pdf, pwa |
| physicsOfWaves | 17/17 | 0 | 0 | 0 | 0 | pwa |
| principlesOfMechanics | 12/12 | 0 | 0 | 0 | 0 | pwa |
| quantumComputingForTheQuantumCurious | 11/11 | 0 | 0 | 0 | 0 | pdf, pwa |
| quantumMechanics | 13/13 | 0 | 0 | 0 | 0 | animations, docx, h5p, pdf, pwa |
| thermodynamics | 25/25 | 0 | 0 | 0 | 0 | pwa |
| understandingMusicTheory | 48/48 | 0 | 0 | 0 | 0 | notation, pwa |
| universityPhysicsIClassicalMechanics | 15/15 | 0 | 0 | 0 | 0 | pwa |
| variationalPrinciples | 25/25 | 0 | 0 | 0 | 0 | pwa |

## Editorial coverage

Counts are pages with a recognized heading, bold label or directive. A dash means the audit found no matching markup. The last column counts solution directives needing a link or visibility review.

| Book | Objectives | Examples | Exercises | Solutions | Summaries | Solutions to review |
|---|---:|---:|---:|---:|---:|---:|
| opiniatedMystmdBookTemplate | — | — | 1 | 1 | — | 0 |
| atomicPhysicsForEveryone | 11 | 6 | 11 | 3 | 7 | 0 |
| beginningStatistics | 11 | 11 | 11 | 11 | 11 | 0 |
| dynamicsTextbook | 13 | 13 | 14 | 12 | 13 | 0 |
| energyAndHumanAmbitions | — | 17 | 20 | — | — | 0 |
| generalChemistry | 24 | 24 | 24 | 24 | 24 | 0 |
| generalOrganicBiologicalChemistry | 20 | 18 | 21 | 20 | 20 | 0 |
| introductoryChemistry | 84 | 82 | 99 | 99 | 84 | 0 |
| modernClassicalMechanics | — | 10 | 8 | — | 3 | 0 |
| modernPhysics | 14 | 14 | 14 | 14 | 14 | 0 |
| modernPhysicsLab | 14 | — | 14 | — | — | 0 |
| musicTheory | — | 4 | 3 | — | 1 | 0 |
| opticsTextbook | 1 | 9 | 17 | 6 | 12 | 0 |
| physicsOfMusic | 15 | 15 | 15 | 15 | 15 | 0 |
| physicsOfWaves | — | 4 | 14 | — | — | 0 |
| principlesOfMechanics | — | 10 | 10 | 10 | — | 0 |
| quantumComputingForTheQuantumCurious | 1 | 5 | — | 1 | 9 | 0 |
| quantumMechanics | 12 | 12 | 12 | 12 | 12 | 0 |
| thermodynamics | — | 10 | 11 | 10 | 10 | 0 |
| understandingMusicTheory | — | — | — | — | 1 | 0 |
| universityPhysicsIClassicalMechanics | — | 13 | 13 | 13 | 13 | 0 |
| variationalPrinciples | 1 | 17 | 14 | 2 | 17 | 0 |

## opiniatedMystmdBookTemplate

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> The sample chapters demonstrate the target markup. There is no deferred gap in this starter.

- Verification runs `node scripts/verify-book.mjs && node --test tests/site.test.mjs`

## atomicPhysicsForEveryone

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Worked examples are `{prf:example}` with the solution written in the open. Problems are `{exercise}` with a manual `:enumerator:`, and headings already contain their numbers. Aligning this converted book to hidden `{solution}` dropdowns is deferred so the source numbering stays intact.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## beginningStatistics

- Recognized variation in `build — Validate rendered HTML after MyST builds.`
- Recognized variation in `check — Validate rendered HTML after MyST builds.`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Stylesheet `css/custom.css`
- deploy inputs `[{"build-command": "npm run check", "output-dir": "_build/html"}]`
- Presentation gap recorded by the book
> Learning objectives and key takeaways use MyST callouts, and worked examples use admonitions. Source questions and answer lists retain their numbering, including deliberately empty even-numbered answer slots. Answer groups are dropdowns. This preserves the source pedagogy; newly authored exercises should use the standard exercise/solution directives. Appendix probability tables retain their original high-resolution scans and descriptive alternative text.

- Verification runs `node scripts/verify-book.mjs && python3 scripts/verify_book.py`

## dynamicsTextbook

- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `styles/book.css`
- Presentation gap recorded by the book
> Learning objectives use `{note}` and key takeaways and important equations use `{important}`. Worked examples use `{prf:example}` with visible solutions. Each `{exercise}` links to its answer in Appendix C. Preserve source numbers and the return links. After PDF extraction run `python3 scripts/link_references.py` to restore labels and callouts.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## energyAndHumanAmbitions

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Worked examples use `{prf:example}` with source numbers and labels. Definitions remain numbered callouts. Keep the ordered problem lists and their original numbering.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## generalChemistry

- Recognized variation in `build — Validate rendered HTML after MyST builds.`
- Recognized variation in `check — Validate rendered HTML after MyST builds.`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `css/custom.css`
- deploy inputs `[{"build-command": "npm run build", "node-options": "--max-old-space-size=6144", "output-dir": "_build/html", "pre-build-command": "npm run verify"}]`
- Presentation gap recorded by the book
> The source's numbered problems, examples, and answer lists remain in their original order and grouping. Recasting them into individual exercise/solution pairs would imply associations not present in the source. Learning objectives, key takeaways, and source callouts become MyST admonitions; source glossary definitions and notes become footnotes. Equations, tables, and figure captions retain source numbers and linked source labels. Figures receive source-derived alternative text; uncaptioned illustrations use a chapter-based fallback. Add richer descriptions during editorial review.
>
> Preserve source attribution and third-party credits. Make editorial corrections in Markdown and document substantive changes in SOURCES.md. Rerunning the importer overwrites converted pages.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## generalOrganicBiologicalChemistry

- Recognized variation in `build — Validate rendered HTML after MyST builds.`
- Recognized variation in `check — Validate rendered HTML after MyST builds.`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Stylesheet `css/custom.css`
- deploy inputs `[{"build-command": "npm run check", "output-dir": "_build/html"}]`
- Presentation gap recorded by the book
> Learning objectives, key takeaways, and source callouts become MyST admonitions. Source question and answer groups retain their original numbering and order: the HTML does not always pair individual questions with answers, so the conversion preserves that pedagogy. Glossary definitions become footnotes; tables become MyST list tables. Every figure has alternative text, drawn from its title or surrounding source context for retained instructional artwork and written explicitly for replacements. An import is not a new scientific or medical edition; source-era statements remain except for documented figure-related corrections.

- Verification runs `node scripts/verify-book.mjs && python3 scripts/verify_book.py`

## introductoryChemistry

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Worked examples and end-of-section problems use `{exercise}` with `{solution}` dropdowns. The source’s own “Example N” and “Exercise N” labels stay in the problem text, because later sentences cite those numbers. Even-numbered answers were not in the student HTML. Display math is `$$` rather than numbered `{math}` blocks; the source does not cross-reference equation numbers. Cancellation strokes on units are not drawn; KaTeX rejects the combining strike used for them, and the sentence above each factor still says the unit cancels. Margin definitions from the HTML are kept in parentheses after the bold term.

- Verification runs `node scripts/verify-book.mjs`

## modernClassicalMechanics

- Recognized variation in `build — Execute notebooks during the strict build.`
- Recognized variation in `check — Execute notebooks during the strict build.`
- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `css/custom.css`
- ci inputs `[{"build-command": "npm run check", "pre-build-command": "python -m ipykernel install --user --name python3 --display-name \"Python 3\""}]`
- deploy inputs `[{"build-command": "npm run check", "install-ipykernel": true, "output-dir": "_build/html", "pre-build-command": "bash scripts/fetch-exports.sh"}]`
- Presentation gap recorded by the book
> Homework is written as notebook sections titled Exercise N, including paper-and-pencil and Jupyter submissions. It does not use `{exercise}` or `{solution}`. Aligning that computational pedagogy is deferred.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## modernPhysics

- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `plugins/simulation.css`
- ci inputs `[{"build-command": "npm run check", "run-tests": false}]`
- deploy inputs `[{"build-command": "myst build --html --check-links && node scripts/setup-pwa.mjs && node scripts/check-site.mjs", "output-dir": "_build/html", "pre-build-command": "bash scripts/fetch-exports.sh && node scripts/export-metadata.mjs prepare && npm run verify"}]`
- Presentation gap recorded by the book
> Learning objectives use titled `{note}` callouts. Problems use `{exercise}` with `{solution}` dropdowns.
> Figure and equation labels use `chNN` as the chapter token. Exercise and solution labels
> use the existing chapter slug and problem number to preserve published fragment links.

- Verification runs `node scripts/verify-myst.mjs && npm run h5p:check && npm run h5p:prepare && npm run check:project && npm test`

## modernPhysicsLab

- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `css/custom.css`
- deploy inputs `[{"build-command": "npm run check", "output-dir": "_build/html", "post-build-command": "node scripts/setup-pwa.mjs"}]`
- Presentation gap recorded by the book
> Experiments use `{exercise}` directives and do not attach a hidden `{solution}` dropdown. Solution markup is deferred.

- Verification runs `node scripts/verify-book.mjs`

## musicTheory

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Figures, captions, and quotations are raw HTML, and chapters have no `{exercise}` or `{solution}` directives. That older web-textbook markup is left in place until a later presentation pass.

- Verification runs `node scripts/verify-book.mjs`

## opticsTextbook

- Recognized variation in `build — Copy exports and inject scripts before the custom PWA installer.`
- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `pwa — Use the custom npm setup-pwa installer.`
- Stylesheet `css/custom.css`
- ci inputs `[{"build-command": "npm run check", "run-tests": false}]`
- deploy inputs `[{"build-command": "bash scripts/deploy-site.sh && node scripts/check-site.mjs", "node-options": "--max-old-space-size=8192", "output-dir": "_build/html", "pre-build-command": "npm run verify", "setup-typst": true, "timeout-minutes": 45}]`
- Presentation gap recorded by the book
> Problems are bold `**Problem X.Y**` on child pages, as described in [`doc/STYLE_GUIDE.md`](https://github.com/QuadriviumPress/opticsTextbook/blob/main/doc/STYLE_GUIDE.md). Callouts already use `{note}`, `{important}`, `{tip}`, and `{warning}`. There is no `{exercise}` or `{solution}` directive. Rewriting problem sets is deferred.

- Verification runs `node scripts/verify-myst.mjs && npm run lint:quiet && npm run validate:references -- --quiet && npm run standardize:labels:check -- --quiet && npm run validate:images -- --quiet && npm run validate:style:quiet && npm run validate:alt-text -- --strict && npm test`

## physicsOfMusic

- Recognized variation in `start — Run MyST through the book wrapper.`
- Recognized variation in `build — Run MyST through the book wrapper.`
- Recognized variation in `check — Run MyST through the book wrapper.`
- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `css/custom.css`
- ci inputs `[{"build-command": "npm run check", "run-tests": false}]`
- deploy inputs `[{"build-command": "node scripts/run-myst.mjs build --html --check-links && node scripts/setup-pwa.mjs && node scripts/check-site.mjs", "output-dir": "_build/html", "pre-build-command": "bash scripts/fetch-exports.sh && node scripts/export-metadata.mjs prepare && npm run verify"}]`
- Presentation gap recorded by the book
> Problems already use `{exercise}` and `{solution}` dropdowns. Fences are colon-style (`:::`) and labels use hyphens (`ex-…`) rather than the backtick fences and `ex:` labels in the presentation skill. Fence and label alignment is deferred.

- Verification runs `node scripts/verify-myst.mjs && npm run h5p:check && npm run h5p:prepare && npm run check:project && npm test`

## physicsOfWaves

- Stylesheet `css/chapter-callouts.css`
- Presentation gap recorded by the book
> Problems are `{exercise}` directives with a manual `:enumerator:`. Chapter numbers are typed into headings, and the sampled chapters do not hide answers in `{solution}` dropdowns. Source numbering is kept until a later presentation pass.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## principlesOfMechanics

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Problems are `{exercise}` directives with a manual `:enumerator:` under `## Problems`. They do not use `{solution}` dropdowns. Adding hidden solutions is deferred so the converted problem numbers stay as published.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## quantumComputingForTheQuantumCurious

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> The converted edition keeps the source's numbered questions and immediate
> answers in the narrative. Converting them wholesale to `{exercise}` and
> dropdown `{solution}` directives would change that teaching sequence. Use the
> shared presentation pattern for new standalone problems when it helps the
> reader; review existing questions individually before converting them.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## quantumMechanics

- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Recognized variation in `.github/dependabot.yml matches book profile`
- Stylesheet `css/custom.css`
- ci inputs `[{"build-command": "npm run check", "run-tests": false}]`
- deploy inputs `[{"build-command": "myst build --html --check-links && node scripts/setup-pwa.mjs && node scripts/check-site.mjs", "output-dir": "_build/html", "pre-build-command": "bash scripts/fetch-exports.sh && node scripts/export-metadata.mjs prepare && npm run verify"}]`
- Presentation gap recorded by the book
> Exercises are a plain numbered list under `## Exercises`, and partial answers use a `{dropdown}` titled Exercise N. The export plugin's `{exercise}` / `{solution}` rewrite is unused on purpose. Switching to those directives is deferred.

- Verification runs `node scripts/verify-myst.mjs && npm run h5p:prepare && python3 scripts/verify_book.py && npm run check:project && npm test`

## thermodynamics

- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Recognized variation in `.github/workflows/deploy.yml matches book profile`
- Stylesheet `css/custom.css`
- ci inputs `[{"build-command": "npm run check", "install-hunspell": true}]`
- deploy inputs `[{"build-command": "npm run build", "install-hunspell": true, "output-dir": "_build/html", "pre-build-command": "npm run verify"}]`
- Presentation gap recorded by the book
> Worked examples use `{prf:example}`. Exercises retain their source labels and numbers. Each existing answer is a linked `{solution}` dropdown. Exercises 8.5 and 10.1 have no supplied answer in the converted chapters.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## understandingMusicTheory

- Recognized variation in `.github/workflows/ci.yml matches book profile`
- Stylesheet `css/custom.css`
- ci inputs `[{"build-command": "npm run check", "run-tests": false}]`
- Presentation gap recorded by the book
> Chapters do not use `{exercise}` or `{solution}`. Notation is rendered by the `notation:*` scripts. Exercise markup is deferred.

- Verification runs `node scripts/verify-book.mjs`

## universityPhysicsIClassicalMechanics

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Problems are heading trees (`### Problem 1`), sometimes with an explicit target. They are not `{exercise}` directives, and answers are not `{solution}` dropdowns. The LibreTexts heading style is kept until a later presentation pass.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`

## variationalPrinciples

- Stylesheet `css/custom.css`
- Presentation gap recorded by the book
> Problem sets are `### Problems` headings rather than `{exercise}` / `{solution}` directives. The converted reference markup is kept until a later presentation pass.

- Verification runs `node scripts/verify-myst.mjs && python3 scripts/verify_book.py`
