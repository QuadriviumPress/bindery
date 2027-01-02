# MyST functional audit, 2 January 2027

This review covers 21 books and the template using MyST 1.15.0 and myst-tools
2.16.0. The follow-up changes are summarized below.

## File cleanup

Of 87 review candidates, 65 were [archived with checksums](myst-history.md#january-2027-cleanup)
(5,172,767 bytes), one Optics dependency note was merged into maintenance,
and the editable Music Theory handout now has a README link. The remaining
20 deserve to stay in the scan so that future changes receive review.

- Eight figure or simulation records retain replacement decisions, credits,
  inventories and review evidence across five books.
- Eight Optics files cover the bibliography, contributor guidance, conventions,
  style, maintenance, offline reading, the documentation index and agent guidance.
- Two figure wrappers select the book's Python inputs for
  [figure CI](../.github/workflows/figures.yml). Two smoke wrappers pass the
  book root to the packaged checker through the
  [export workflow](../.github/workflows/export-smoke.yml) and `test:exports`.

Clean builds at the previous revisions and with the cleanup used the pinned
theme and the book's Pages path. The SHA-256 multisets of all published
`_public` files matched, including multiplicities, for Music Theory (386) and
Thermodynamics (333). These removals save checkout space. They did not reduce
published asset bytes. Reusing the MyST site cache across revisions doubled
the observed asset count and tripped Music Theory's budget. Clean both
generated site and HTML directories before comparing revisions.

Both Thermodynamics extractions kept 338 page slots. From PDF page 8 onward,
all block records and all 294 regenerated images matched between runs. The
current renderer's front matter differs from the historical files. It emitted
a page 2 SVG instead of the historical page 1 JPEG. The archived files are
recoverable from Git. No chapter was regenerated in the working tree.

## Implementation and verification

The follow-up release of myst-tools 2.17.0 uses the optimizer's existing
static-book decision for offline indexing. It preserves online resources,
notebook runtimes and unknown themes. In a saved Thermodynamics edition,
Chromium opened a deep link offline, rendered math, navigated with Arrow
Right and found results for “entropy” without requesting Thebe.

The offline test also exposed a separate problem in the nested H5P player.
Its blank child frame could not retrieve the cached styles and scripts.
With myst-media 1.4.1, the player mounts in the existing book iframe.
A saved Modern Physics chapter displayed its animation and graded a quiz
answer offline. External simulations still require their remote hosts.

Optics now shares one strict HTML build between both validators and finishes
the same output with offline setup and site checks. The tests cover failure
of each stage. The unused Optics bindings, notation import, PDF cut helper and
unused ink scan were removed. Before and after extraction produced identical
document JSON across 481 Energy and Human Ambitions pages and 338
Thermodynamics pages. Both notation checks passed.

The six repeated function groups remain tracked. Paragraph and table methods
use book-specific emitters, bibliography flushing captures surrounding state,
font classification uses local font sets, and the chapter entry points call
different conversion routines. The small URL formatting helper is separable,
but a new shared conversion module for it alone would add another managed
file to both books. Revisit it when more text helpers can move together.

The findings below describe the pre-release baseline.

## Highest priority

1. **Avoid the second Optics HTML build.** In `opticsTextbook/package.json`,
   `check` calls `verify`, then runs a strict site build with link checks.
   `scripts/validation/validate-content.js:6` already builds HTML with link
   checks and shares diagnostics between the image and reference validators.
   Capture the strict build's diagnostics once and feed both validators before
   running the remaining site stages. Preserve standalone checks and test
   missing labels, missing images and network errors. Simply dropping the
   validators would lose their book-specific reports.
2. **Test a smaller offline edition for static books.** All 22 live
   `offline-edition.json` inventories contained the same 119 Thebe runtime
   paths. The [download code](../packages/myst-tools/pwa/download.js) fetches
   them in batches of six on an explicit save. The pinned builds measured
   3,832,380 uncompressed bytes per book for those files. The 19 home pages
   marked `qp-static-reader` therefore represent an estimated 72.8 MB across
   one full save of each, with 2,261 requests potentially avoidable. This
   estimate excludes compression and does not describe normal page loads.

   [Reader optimization](../packages/myst-tools/reader-performance.mjs)
   guards automatic Thebe startup. Other dynamic imports can still run.
   Test a conditional exclusion in the [offline index](../packages/myst-tools/offline-edition.mjs)
   with network access disabled after saving. Exercise deep links, search,
   navigation, math, H5P, simulations, updates and removal. Keep the full
   runtime for Dynamics, Modern Classical Mechanics and Optics, whose live
   home pages lacked the marker, and whenever the theme is unrecognized.
   Leave the online files available. The scan alone cannot prove runtime safety.

## Small code removals to consider

A lexical scope scan covered 74 JavaScript files in the shared packages and
book scripts and plugins. Exports and browser globals were reviewed separately.
The Python scan examined top-level private functions in 229 book scripts and
checked name references across each book's tooling. These are static findings.

- In Optics `scripts/validation/`, remove the unused `ensureDirectory` import
  and write-only `mathStart` and `hasLabel` variables in `lint-markdown.js`
  (43, 131–153). Preserve the actual blank-line check. Other unused items
  are `ensurePath` in `validate-alt-text.js:21`, `findCorrespondingAiFile`
  in `validate-images.js:229`, two report imports in `validate-references.js:33`
  and the unconsulted `calloutGuidelines` table in `validate-style-guide.js:276`.
  Keep the deprecated directive check below it.
- Remove the unused `fileURLToPath` import in the shared
  [notation engine](../config/myst/shared/notation-engine.mjs#L4), then sync
  Physics of Music and Understanding Music Theory.
- The shared [PDF block extractor](../config/myst/shared/pdf_blocks.py#L428)
  defines `_refine_cut` without a caller in either Thermodynamics or Energy
  and Human Ambitions. Compare both books' extraction fixtures before removal.
  The duplication scan also reports six repeated function groups, five in
  these PDF conversions and one in the Waves and Variational Principles entry
  points. Sharing a function requires matching inputs and behavior. The two
  `check-exports.py` variants enforce different solution, order and print rules.

## Features and dependencies to retain

- In the Physics of Waves comparison, native MyST offered the theme switch,
  file downloads and next-page link. Right Arrow advanced only with the
  [keyboard handler](../packages/myst-tools/keyboard.mjs). Only the enhanced
  edition registered the worker and offered offline saving and removal.
  Keep these controls. The [theme bridge](../packages/myst-tools/openlyceum-theme.js)
  sends a color profile to embedded simulations. It adds no second theme picker.
- [Reading history](../packages/myst-tools/reading-history.json) contains an
  earlier stylesheet digest used to recognize safe CSS upgrades. It records
  no reader activity. In local HTML snapshots, only the hint and error class
  names among shared `myst-*` CSS classes were absent. Both are alternatives
  in grouped rules. Static output cannot establish coverage of hydrated,
  responsive or future callouts. Keep these selectors.
- The 22 manifests contain 277 npm script entries. Export, import, notation
  and figure commands include manual entry points and reusable workflow calls.
  No dependency removal is justified by local import counts alone. The
  [tools package](../packages/myst-tools/package.json) requires Sharp and YAML
  peers. The [media package](../packages/myst-media/package.json) expects
  fflate and its H5P preparation reads h5p-standalone from the book's installation.
- Exact duplicate offline files accounted for only 22,535 bytes in Music Theory
  and 78,092 bytes in Thermodynamics. Some are ordinary and maskable icons with
  different manifest roles. Keep those paths.

## Rechecking

Run `scripts/quire myst cruft /tmp/myst-review`, `scripts/quire myst audit`
and `scripts/quire myst duplication` from Bindery. Compare deployed manifest
paths with the static marker in each home page and measure uncompressed file
sizes in a clean build using the pinned theme. The checks above do not cover
every interactive state or rebuild the full print and office editions.
