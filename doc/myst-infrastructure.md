# MyST infrastructure inventory

Regenerate with `python3 scripts/myst_inventory.py`. Add `--json` for file fingerprints, commands, workflow inputs, profile settings and individual findings.

| Repository | Blocking | Migrations | Review | Exceptions |
|---|---:|---:|---:|---:|
| opiniatedMystmdBookTemplate | 0 | 0 | 0 | 0 |
| atomicPhysicsForEveryone | 0 | 0 | 0 | 0 |
| beginningStatistics | 0 | 0 | 0 | 0 |
| dynamicsTextbook | 0 | 0 | 0 | 0 |
| energyAndHumanAmbitions | 0 | 0 | 0 | 0 |
| generalChemistry | 0 | 0 | 0 | 0 |
| generalOrganicBiologicalChemistry | 0 | 0 | 0 | 0 |
| introductoryChemistry | 0 | 0 | 0 | 0 |
| modernClassicalMechanics | 0 | 0 | 0 | 0 |
| modernPhysics | 0 | 0 | 0 | 0 |
| modernPhysicsLab | 0 | 0 | 0 | 0 |
| musicTheory | 0 | 0 | 0 | 0 |
| opticsTextbook | 0 | 0 | 0 | 0 |
| physicsOfMusic | 0 | 0 | 0 | 0 |
| physicsOfWaves | 0 | 0 | 0 | 0 |
| principlesOfMechanics | 0 | 0 | 0 | 0 |
| quantumComputingForTheQuantumCurious | 0 | 0 | 0 | 0 |
| quantumMechanics | 0 | 0 | 0 | 0 |
| thermodynamics | 0 | 0 | 0 | 0 |
| understandingMusicTheory | 0 | 0 | 0 | 0 |
| universityPhysicsIClassicalMechanics | 0 | 0 | 0 | 0 |
| variationalPrinciples | 0 | 0 | 0 | 0 |

## Cross-book differences

- Review — Repeated function 1fca4c1778fc: energyAndHumanAmbitions/scripts/emit.py:112 (para), thermodynamics/scripts/emit.py:132 (para)
- Review — Repeated function 334728b422da: energyAndHumanAmbitions/scripts/emit.py:202 (_table_body), thermodynamics/scripts/emit.py:232 (_table_body)
- Review — Repeated function 6e2b4630575f: energyAndHumanAmbitions/scripts/emit.py:368 (flush), thermodynamics/scripts/emit.py:445 (flush)
- Review — Repeated function afbfa8f06943: physicsOfWaves/scripts/build_book.py:218 (main), variationalPrinciples/scripts/build_book.py:247 (main)
- Review — Repeated function b5e67cf53b5b: energyAndHumanAmbitions/scripts/mathtext.py:75 (font_class), thermodynamics/scripts/mathtext.py:87 (font_class)
- Review — Repeated function d23d6cb0dad6: energyAndHumanAmbitions/scripts/emit.py:26 (_mono_run), thermodynamics/scripts/emit.py:32 (_mono_run)
- Assembles each source edition's chapters and front matter — Variants scripts/build_book.py: energyAndHumanAmbitions  /  physicsOfWaves  /  thermodynamics  /  variationalPrinciples
- Source URLs and conversion settings for one edition — Variants scripts/config.py: physicsOfWaves  /  thermodynamics  /  variationalPrinciples
- Writes the page layout of one PDF edition — Variants scripts/emit.py: energyAndHumanAmbitions  /  thermodynamics
- Extracts text and images from one PDF layout — Variants scripts/extract.py: energyAndHumanAmbitions  /  thermodynamics
- Ledger and drawings for replacement figures in one book — Variants scripts/figure_replacements.py: beginningStatistics  /  generalChemistry  /  generalOrganicBiologicalChemistry
- Draws one book's logo and icons — Variants scripts/figures/brand_assets.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch04_figures.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch05_figures.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch10_figures.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch11_figures.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch12_figures.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch13_figures.py: modernPhysics  /  physicsOfMusic
- Artwork for one chapter — Variants scripts/figures/ch14_figures.py: modernPhysics  /  physicsOfMusic
- Sets one book's figure palette and composition helpers — Variants scripts/figures/figstyle.py: modernPhysics  /  physicsOfMusic
- Quiz questions and settings passed to the shared quiz engine — Variants scripts/generate-h5p-quizzes.mjs: modernPhysics  /  physicsOfMusic
- Imports one publisher's pages, credits and assets — Variants scripts/import_source.py: beginningStatistics  /  generalChemistry  /  generalOrganicBiologicalChemistry
- Reads the column and page geometry of one PDF edition — Variants scripts/layout.py: energyAndHumanAmbitions  /  thermodynamics
- Edition-specific math cleanup, attribution filters and callout formatting — Variants scripts/libretexts_rules.py: physicsOfWaves  /  variationalPrinciples
- Repairs fonts and equation layout specific to one PDF edition — Variants scripts/mathtext.py: dynamicsTextbook  /  energyAndHumanAmbitions  /  thermodynamics
- Score definitions and font settings passed to the shared notation engine — Variants scripts/render-notation.mjs: physicsOfMusic  /  understandingMusicTheory
- Draws the replacement figures for one book — Variants scripts/render_figures.py: beginningStatistics  /  energyAndHumanAmbitions  /  generalOrganicBiologicalChemistry  /  thermodynamics
- Cleans text artifacts specific to one PDF edition — Variants scripts/textutil.py: energyAndHumanAmbitions  /  thermodynamics
- Content checks for one book (structure, links and images use the shared verifier) — Variants scripts/validate-project.mjs: modernPhysics  /  physicsOfMusic
- Content checks for one book (structure, links and images use the shared verifier) — Variants scripts/verify-book.mjs: introductoryChemistry  /  modernPhysicsLab  /  musicTheory  /  understandingMusicTheory
- Content checks for one book (structure, links and images use the shared verifier) — Variants scripts/verify_book.py: beginningStatistics  /  dynamicsTextbook  /  energyAndHumanAmbitions  /  generalChemistry  /  generalOrganicBiologicalChemistry  /  physicsOfWaves  /  thermodynamics  /  variationalPrinciples
