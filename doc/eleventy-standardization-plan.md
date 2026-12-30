# Streamlining the Eleventy textbooks

Proposed December 30, 2026. This plan covers the 12 active Eleventy repositories in the [Bindery catalog](../structure/repos.json). Counts come from local source inspection. Build times, runtime behavior and live deployment health still need a baseline.

## Recommendation

Give maintainers one way to audit, update, test and publish Eleventy books through Quire. Follow the [MyST audit model](myst-drift.md) with a smaller Eleventy contract. Share the reader and publishing machinery first. Keep the source converters close to their books until tests establish which parts can safely move.

The first useful deliverable is a read-only report that explains why a book differs and shows what a proposed update would touch. The first shared code should be a reader component that can be verified without changing textbook content or URLs.

## What the repositories show

All 12 declare Eleventy `4.0.0-alpha.13`, npm `11.20.0`, a build command of `eleventy` and output in `_site`. Keep the toolchain fixed during migration. Evaluate an Eleventy upgrade separately.

| Source family | Repositories | Behavior to preserve |
| --- | --- | --- |
| OpenStax CNXML (4) | astronomy, calculus-bundle, college-physics-bundle, university-physics-bundle | Source submodules, MathML, numbering, media attribution, volume navigation and root hosting where supported |
| LaTeX (7) | classicalMechanics, differentialEquations, electromagneticsVolOneTextbook, electromagneticsVolTwoTextbook, mecmath-elementary-calculus, mecmath-trigonometry, mecmath-vector-calculus | Local macros, figure conversion, TeX dependencies, indexes, cross-references and chapter PDFs |
| Markdown (1) | college-physics-textbook | SUMMARY.md ordering, Markdown extensions, content checks, search generation and dedicated PDF and link workflows |

Three findings determine the order of work.

- All 12 carry reader JavaScript. Byte comparisons give two versions each of icons.js and search-ui.js, and three each of book-viewer.js and search.js. The search interfaces differ in how they wait for the sidebar. Test delayed startup and duplicate initialization before choosing one implementation.
- Eleven books run `update:vendor` before deployment builds. Eight have a local chapter PDF action. The catalog's simple install and build recipe misses steps required to reproduce a release from a clean checkout.
- The 12 Eleventy configs have 11 distinct versions. The 11 verify-build.js files have 10. A whole-file sync would risk losing real checks. Extract shared functions behind small local entry points.

## Eight phases

Each phase should be reviewable and reversible in each affected repository. Finish the pilot checks before expanding a change to the remaining books.

| Phase | Work | Exit condition |
| --- | --- | --- |
| 1. Inventory | Add `quire eleventy audit` with book selection, JSON and CI output. Read the catalog, manifests, lockfiles, workflows, source requirements, reader assets and tracked build products. Report missing checkouts separately. | All 12 appear with file-level evidence. Audit changes no files. Record clean-build prerequisites, output counts, warnings and timings before migration. |
| 2. Define the contract | Add a schema and family defaults under `config/eleventy/`. Derive capabilities such as chapter PDFs, volume navigation, figure preparation and root hosting from declared inputs. Validate them against actual scripts. | All books resolve to a documented build sequence. Fixtures catch missing preparation, conflicting settings and unknown overrides. |
| 3. Standardize commands | Provide consistent install, prepare-assets, build, verify, serve and release entry points. Preserve existing npm commands as wrappers. Add a scoped sync preview and explicit apply mode for managed files. | A clean checkout builds without a sibling Bindery checkout. Repeating sync produces no diff. Local edits to managed files are reported before replacement. |
| 4. Share the reader | Move icons, search UI, search loading and navigation into a versioned Bindery distribution. Start with identical files. Keep book configuration, branding, math setup and cache scope explicit. | Browser tests cover sidebar startup, keyboard search, result links, previous/next navigation, theme persistence and narrow screens. Existing public asset URLs still work. |
| 5. Share build utilities | Extract vendor copying, search serialization and common HTML verification. Keep page selection, index fields, math inputs and source-specific assertions in adapters. | Compare route sets, anchors, search records and representative queries against phase 1. Broken-link, missing-media and bad-numbering fixtures still fail where applicable. |
| 6. Consolidate CI and releases | Reuse Bindery workflows or composite actions for checkout, dependency setup, build, verification and Pages upload. Share PDF orchestration across the eight consumers after comparing their inputs. | Pilot CI builds from fresh clones. Release tests verify the final site after PDF generation, including downloads and search. Keep existing root-host checks, lint, unit tests and specialist jobs. |
| 7. Migrate the fleet | Roll out in the waves below. Generate per-book maintenance instructions and a capability matrix from the contract. Remove superseded copies only after parity checks. | Every repository passes its existing checks and shared tests. Review meaningful output differences and document intended changes. |
| 8. Enforce and maintain | Make unexplained drift blocking in CI. Add a scheduled fleet audit, package update preview and a new-book guide. Test that a deliberately modified managed asset fails the audit. | 12/12 conform, no unexplained differences, no pending sync changes. After an authorized release, verify the deployed revision, entry page, chapter, search and applicable PDF links for each book. |

## Pilot and rollout

1. Pilot **astronomy** for CNXML and root hosting, **classicalMechanics** for LaTeX and PDFs, and **college-physics-textbook** for Markdown and its custom checks. Capture the Markdown checks early, then migrate its workflow last.
2. Extend to **calculus-bundle** to exercise multiple volumes and **mecmath-trigonometry** to exercise TeX resources and figure generation. Check a cold build as well as a cached build.
3. Migrate the two remaining physics bundles, both electromagnetics volumes, differentialEquations and the other two MecMath books. Run each family in a separate batch to isolate failures.

## Implementation boundaries

- Reuse catalog selection, reporting and dry-run conventions from MyST. Keep Eleventy rules independent of MyST-specific configuration. Avoid a second manually maintained book list.
- Prefer a pinned package for shared runtime and build code. Test installation under the same permissions as a public clone. If public installation is unavailable, use deterministic, versioned file sync with checksums. Keep one authoritative source for each managed file.
- Keep ordinary HTML builds independent of PDF generation. For releases, preserve the initial render, PDF generation, final render and index refresh wherever required. Measure each step before introducing caches or removing a render.
- Preserve original sources, licenses, attribution, local macros and existing URLs. Test service worker upgrades for stale content and cross-book cache collisions. Keep a previous package version or generated snapshot available for rollback.
- Track maintenance effort by counting independently edited copies per shared component and files touched by a sample update. Track cold and warm build times separately. Set performance targets after measuring the pilots.

The first implementation milestone ends after phases 1 and 2. Review the report and resolved build recipes before making any fleet-wide edits.
