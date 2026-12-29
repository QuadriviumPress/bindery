# MyST infrastructure inventory

Regenerate with `python3 scripts/myst_inventory.py`. Add `--json` for file fingerprints, commands, workflow inputs, profile settings and individual findings.

| Repository | Blocking | Migrations | Review | Exceptions |
|---|---:|---:|---:|---:|
| opiniatedMystmdBookTemplate | 0 | 0 | 1 | 0 |
| atomicPhysicsForEveryone | 0 | 0 | 1 | 0 |
| beginningStatistics | 0 | 0 | 1 | 0 |
| dynamicsTextbook | 0 | 0 | 1 | 0 |
| energyAndHumanAmbitions | 0 | 0 | 1 | 0 |
| generalChemistry | 0 | 0 | 1 | 0 |
| generalOrganicBiologicalChemistry | 0 | 0 | 1 | 0 |
| introductoryChemistry | 0 | 0 | 1 | 0 |
| modernClassicalMechanics | 0 | 0 | 0 | 0 |
| modernPhysics | 0 | 0 | 2 | 0 |
| modernPhysicsLab | 0 | 0 | 1 | 0 |
| musicTheory | 0 | 0 | 1 | 0 |
| opticsTextbook | 0 | 0 | 1 | 2 |
| physicsOfMusic | 0 | 0 | 1 | 0 |
| physicsOfWaves | 0 | 0 | 1 | 0 |
| principlesOfMechanics | 0 | 0 | 1 | 0 |
| quantumComputingForTheQuantumCurious | 0 | 0 | 1 | 0 |
| quantumMechanics | 0 | 0 | 2 | 0 |
| thermodynamics | 0 | 0 | 1 | 0 |
| understandingMusicTheory | 0 | 0 | 1 | 0 |
| universityPhysicsIClassicalMechanics | 0 | 0 | 1 | 0 |
| variationalPrinciples | 0 | 0 | 1 | 0 |

## Cross-book differences

- Upgrade shared packages — Versions @quadriviumpress/myst-media: 1.1.0 (modernPhysics, opticsTextbook)  /  1.4.0 (physicsOfMusic)  /  1.3.0 (quantumMechanics)
- Upgrade shared packages — Versions @quadriviumpress/myst-tools: 2.8.0 (opiniatedMystmdBookTemplate, atomicPhysicsForEveryone, beginningStatistics, dynamicsTextbook, energyAndHumanAmbitions, generalChemistry, generalOrganicBiologicalChemistry, introductoryChemistry, modernPhysics, modernPhysicsLab, musicTheory, physicsOfMusic, physicsOfWaves, principlesOfMechanics, quantumComputingForTheQuantumCurious, quantumMechanics, thermodynamics, understandingMusicTheory, universityPhysicsIClassicalMechanics, variationalPrinciples)  /  2.9.0 (modernClassicalMechanics, opticsTextbook)
- Verify renderer and header requirements — Versions pip/pillow: https://codeload.github.com/python-pillow/Pillow/tar.gz/f1d7ae17507a9131ee5f7599dd045a6ef4d40e08#sha256=df52016021bf423b62e56a09d5feb303d3ff429c320df4b2dbe7dff6bff25e05 (modernPhysics)  /  13.0.0 (modernPhysicsLab, physicsOfMusic, quantumMechanics)
- Preserve source conversion rules and compare helpers — Variants scripts/build_book.py: energyAndHumanAmbitions  /  physicsOfWaves  /  thermodynamics  /  variationalPrinciples
- Preserve source conversion rules and compare helpers — Variants scripts/config.py: physicsOfWaves  /  thermodynamics  /  variationalPrinciples
- Preserve source conversion rules and compare helpers — Variants scripts/crawl_libretexts.py: physicsOfWaves  /  variationalPrinciples
- Preserve source conversion rules and compare helpers — Variants scripts/emit.py: energyAndHumanAmbitions  /  thermodynamics
- Preserve source conversion rules and compare helpers — Variants scripts/extract.py: energyAndHumanAmbitions  /  thermodynamics
- Compare renderer infrastructure and preserve artwork — Variants scripts/figure_replacements.py: beginningStatistics  /  generalChemistry  /  generalOrganicBiologicalChemistry
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/brand_assets.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch04_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch05_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch10_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch11_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch12_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch13_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/ch14_figures.py: modernPhysics  /  physicsOfMusic
- Compare renderer infrastructure and preserve artwork — Variants scripts/figures/figstyle.py: modernPhysics  /  physicsOfMusic
- Extract common checks and keep content adapters — Variants scripts/generate-h5p-quizzes.mjs: modernPhysics  /  physicsOfMusic
- Preserve source conversion rules and compare helpers — Variants scripts/html_to_myst.py: introductoryChemistry  /  physicsOfWaves  /  variationalPrinciples
- Preserve source conversion rules and compare helpers — Variants scripts/import_source.py: beginningStatistics  /  generalChemistry  /  generalOrganicBiologicalChemistry
- Preserve source conversion rules and compare helpers — Variants scripts/layout.py: energyAndHumanAmbitions  /  thermodynamics
- Preserve source conversion rules and compare helpers — Variants scripts/mathtext.py: dynamicsTextbook  /  energyAndHumanAmbitions  /  thermodynamics
- Extract common checks and keep content adapters — Variants scripts/render-notation.mjs: physicsOfMusic  /  understandingMusicTheory
- Compare renderer infrastructure and preserve artwork — Variants scripts/render_figures.py: beginningStatistics  /  energyAndHumanAmbitions  /  generalOrganicBiologicalChemistry  /  thermodynamics
- Preserve source conversion rules and compare helpers — Variants scripts/resolve_references.py: physicsOfWaves  /  variationalPrinciples
- Preserve source conversion rules and compare helpers — Variants scripts/textutil.py: energyAndHumanAmbitions  /  thermodynamics
- Extract common checks and keep content adapters — Variants scripts/validate-project.mjs: modernPhysics  /  physicsOfMusic
- Extract common checks and keep content adapters — Variants scripts/verify-book.mjs: introductoryChemistry  /  modernPhysicsLab  /  musicTheory  /  understandingMusicTheory
- Extract common checks and keep content adapters — Variants scripts/verify_book.py: beginningStatistics  /  dynamicsTextbook  /  energyAndHumanAmbitions  /  generalChemistry  /  generalOrganicBiologicalChemistry  /  physicsOfWaves  /  thermodynamics  /  variationalPrinciples
