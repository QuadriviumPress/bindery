# MyST mobile baseline, December 29, 2026

One fresh-profile navigation per live URL with Lighthouse 13.9.1 and Chrome
for Testing 161.0.8219.4 using default simulated mobile throttling. The 21
chapter samples favor large pages. The homepage is a separate control.
The median chapter performance score was 72. These are lab observations.
Other browser checks ran on the same host during parts of the audit.
See [test instructions](myst-test.md#mobile-lighthouse-audits) for repeat runs.

| Book and sample | Performance | Accessibility | Best practices | SEO | LCP (ms) | CLS | Blocking (ms) | Transfer (KiB) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [atomicPhysicsForEveryone](https://quadriviumpress.com/atomicPhysicsForEveryone/ch-09-hyperfine-structure/) | 65 | 95 | 96 | 92 | 2530 | 0.265 | 604 | 1622 |
| [beginningStatistics](https://quadriviumpress.com/beginningStatistics/ch-02-descriptive-statistics/) | 38 | 95 | 96 | 92 | 3555 | 0.417 | 1410 | 1542 |
| [dynamicsTextbook](https://quadriviumpress.com/dynamicsTextbook/ch-01-calculus-and-vectors/) | 54 | 91 | 96 | 100 | 2958 | 0.301 | 875 | 1905 |
| [energyAndHumanAmbitions](https://quadriviumpress.com/energyAndHumanAmbitions/ch-09-climate-change/) | 73 | 91 | 96 | 92 | 5115 | 0 | 189 | 1849 |
| [generalChemistry](https://quadriviumpress.com/generalChemistry/ch-15-chemical-equilibrium/) | 21 | 95 | 96 | 100 | 5235 | 0.447 | 1667 | 3252 |
| [generalOrganicBiologicalChemistry](https://quadriviumpress.com/generalOrganicBiologicalChemistry/ch-15-organic-acids-and-bases-and-so/) | 78 | 95 | 100 | 100 | 3234 | 0 | 341 | 4774 |
| [introductoryChemistry](https://quadriviumpress.com/introductoryChemistry/ch-13-s05-some-special-types-of-equilibr/) | 95 | 95 | 96 | 100 | 2340 | 0 | 86 | 1372 |
| [modernClassicalMechanics](https://quadriviumpress.com/modernClassicalMechanics/notes-10/) | 94 | 93 | 96 | 92 | 2234 | 0 | 150 | 1533 |
| [modernPhysics home](https://quadriviumpress.com/modernPhysics/) | 94 | 94 | 100 | 100 | 1785 | 0.129 | 86 | 1093 |
| [modernPhysics](https://quadriviumpress.com/modernPhysics/ch-05-diffraction-of-light/) | 52 | 93 | 77 | 100 | 3270 | 0.461 | 396 | 7337 |
| [modernPhysicsLab](https://quadriviumpress.com/modernPhysicsLab/exp-11-alkali-spectra-quantum-defect/) | 78 | 95 | 96 | 100 | 2032 | 0.428 | 88 | 1205 |
| [musicTheory](https://quadriviumpress.com/musicTheory/ch-074-schemata-summary/) | 77 | 95 | 96 | 100 | 2107 | 0.415 | 95 | 1135 |
| [opticsTextbook](https://quadriviumpress.com/opticsTextbook/diffraction/) | 51 | 95 | 77 | 92 | 3206 | 0.385 | 629 | 14651 |
| [physicsOfMusic](https://quadriviumpress.com/physicsOfMusic/ch-04-resonance-and-normal-modes/) | 72 | 94 | 77 | 100 | 3525 | 0 | 228 | 5233 |
| [physicsOfWaves](https://quadriviumpress.com/physicsOfWaves/ch-11-two-and-three-dimensions/) | 25 | 95 | 96 | 100 | 4636 | 0.423 | 1974 | 3066 |
| [principlesOfMechanics](https://quadriviumpress.com/principlesOfMechanics/ch-09-central-force-motion/) | 50 | 91 | 96 | 92 | 3264 | 0.378 | 752 | 3081 |
| [quantumComputingForTheQuantumCurious](https://quadriviumpress.com/quantumComputingForTheQuantumCurious/ch-07-entanglement/) | 97 | 95 | 96 | 92 | 2083 | 0 | 68 | 2105 |
| [quantumMechanics](https://quadriviumpress.com/quantumMechanics/ch-05-composite-entanglement/) | 82 | 95 | 100 | 100 | 2774 | 0 | 396 | 2380 |
| [thermodynamics](https://quadriviumpress.com/thermodynamics/ch-04-the-ideal-gas/) | 80 | 91 | 96 | 100 | 2835 | 0 | 415 | 3002 |
| [understandingMusicTheory](https://quadriviumpress.com/understandingMusicTheory/ch-32-interval/) | 94 | 95 | 96 | 100 | 1965 | 0.001 | 214 | 1340 |
| [universityPhysicsIClassicalMechanics](https://quadriviumpress.com/universityPhysicsIClassicalMechanics/ch-09-rotational-dynamics/) | 61 | 95 | 96 | 92 | 2733 | 0.333 | 568 | 1648 |
| [variationalPrinciples](https://quadriviumpress.com/variationalPrinciples/ch-19-mathematical-methods-for-classical-mechanics/) | 17 | 91 | 0 | 100 | 5504 | 0.407 | 5637 | 2190 |

## Local comparison

Three mobile Lighthouse runs per page and reader version, using the same fresh MyST builds, gzip and loopback serving. Each column shows its own median. Other browser tasks overlapped some runs. Treat timing and score changes as estimates.

| Page | Reader | Performance runs | Median | Accessibility | Best practices | SEO | CLS | LCP (ms) | Blocking (ms) | KiB |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Modern Physics · Home | Before | 95, 94, 95 | 95 | 94 | 100 | 100 | 0.129 | 1566 | 51 | 732 |
| Modern Physics · Home | After | 99, 99, 99 | 99 | 100 | 100 | 100 | 0 | 1563 | 0 | 732 |
| Modern Physics · Diffraction | Before | 41, 45, 20 | 41 | 93 | 77 | 100 | 0.461 | 3093 | 998 | 7145 |
| Modern Physics · Diffraction | After | 89, 89, 89 | 89 | 98 | 100 | 100 | 0 | 2905 | 103 | 1987 |
| Beginning Statistics · Descriptive statistics | Before | 41, 44, 46 | 44 | 95 | 96 | 91 | 0.417 | 3219 | 1124 | 1154 |
| Beginning Statistics · Descriptive statistics | After | 66, 63, 61 | 63 | 100 | 100 | 91 | 0 | 3202 | 1134 | 1159 |
| Beginning Statistics · Descriptive statistics | After long-chapter deferral | 80, 79, 80 | 80 | 100 | 100 | 91 | 0 | 3204 | 302 | 1160 |
| Modern Physics · Home | After self-hosted KaTeX | 100, 100, 100 | 100 | 100 | 100 | 100 | 0 | 1353 | 0 | 758 |
| Modern Physics · Diffraction | After self-hosted KaTeX | 92, 91, 91 | 91 | 98 | 100 | 100 | 0 | 2703 | 99 | 1955 |
| Beginning Statistics · Descriptive statistics | After self-hosted KaTeX | 80, 80, 79 | 80 | 100 | 100 | 91 | 0 | 3003 | 368 | 1154 |
| Modern Physics · Home | After lazy chapter figures | 100 | 100 | 100 | 100 | 100 | 0 | 1353 | 0 | 758 |
| Modern Physics · Diffraction | After lazy chapter figures | 93 | 93 | 98 | 100 | 100 | 0 | 2553 | 99 | 1158 |
| Beginning Statistics · Descriptive statistics | After lazy chapter figures | 80 | 80 | 100 | 100 | 91 | 0 | 3004 | 369 | 1102 |
| Modern Physics · Home | After external chapter streams | 100 | 100 | 100 | 100 | 100 | 0 | 1353 | 3 | 758 |
| Modern Physics · Diffraction | After external chapter streams | 99 | 99 | 98 | 100 | 100 | 0 | 1503 | 77 | 1158 |
| Beginning Statistics · Descriptive statistics | After external chapter streams | 92 | 92 | 100 | 100 | 91 | 0 | 1654 | 324 | 1102 |
| Modern Physics · Home | After fetched chapter streams | 100, 100, 100 | 100 | 100 | 100 | 100 | 0 | 1353 | 0 | 758 |
| Modern Physics · Diffraction | After fetched chapter streams | 99, 99, 99 | 99 | 98 | 100 | 100 | 0 | 1653 | 54 | 1144 |
| Beginning Statistics · Descriptive statistics | After fetched chapter streams | 92, 93, 93 | 93 | 100 | 100 | 91 | 0 | 1803 | 284 | 1085 |

Long-chapter deferral applies `content-visibility: auto` to late, math-heavy
exercise lists and display equations in chapters with at least 100 top-level
blocks. Headings, embeds and the opening screen keep normal layout. Print media
and browser find still reach the deferred content. The Modern Physics pages were
unchanged by this pass.

Self-hosted KaTeX copies the theme's 0.15.2 CSS and woff2 fonts into the site,
points the matching client loader at those files, and sets `font-display: swap`.
The stylesheet stays in its original head position so hydration still matches.

Lazy chapter figures keep logo preloads and the first content image, then mark
later figures `loading="lazy"` and drop their unused image preloads. The
Diffraction and Descriptive statistics rows above are one local run each after
that pass; earlier local rows remain three-run medians.

External chapter streams move React Router flight payloads of at least 50 KB
into a sibling `qp-react-stream.js`. Total transfer stays about the same, but
the HTML document shrinks enough for first paint to land sooner. Home pages
keep their smaller inline streams.

Fetched chapter streams store that payload as text in `qp-react-stream.txt`
instead of a script, which avoids compiling it. Three runs of 2.11.0 just before
the change gave Descriptive statistics a median score of 91 and 338 ms blocking.

Low-priority module preloads do not change Lighthouse's simulated scores. With
the network actually throttled in Chromium (1.6 Mbps, 150 ms, local HTTP/2, five
alternating loads), median first paint fell from 1916 to 960 ms on Descriptive
statistics and from 2112 to 1180 ms on Diffraction. Hydration time was unchanged.
