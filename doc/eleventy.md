# Maintaining Eleventy books

The [capability matrix](eleventy-inventory.md) lists the active books. Each one builds independently. Its generated `.bindery/README.md` lists local prerequisites. See the [migration plan](eleventy-standardization-plan.md) for the original baseline and rollout order.

## Build a book

Use Node 26 and npm 11.20.0. Initialize the source submodule for OpenStax books. Install the system packages from the book's `.github/actions/eleventy-setup/action.yml` for figure conversion. For MecMath, include MetaPost, set `TEXMFHOME="$PWD/vendor/texmf"` and run `mktexlsr "$TEXMFHOME"`. Keep generated figures out of Git.

Run these commands from the textbook checkout.

```sh
npm ci
npm run book:check
npm run book:serve
```

The check verifies the local snapshot, prepares vendor files, builds HTML and search, runs local assertions and checks every search destination. The server uses port 4000. Run the check again after editing content to refresh search. For a quick inspection use `npm run book:audit` for managed inputs or `npm run book:verify` for existing output.

Run `npm run book:release` to prepare `_site` locally. For PDF books install Chromium first with `npx playwright install chromium`. College Physics also requires qpdf. A temporary loopback server serves the first build to the local printer. The release checks that all expected downloads are fresh, copies them to the asset directory, rebuilds the site and verifies the published files. College Physics assembles each chapter in summary order and preserves section pagination. After removing or renaming a chapter, run `npm run book:clean` before rebuilding to avoid publishing stale files.

Preview cleanup with `npm run book:clean -- --dry-run`. The command uses Git to remove only ignored build outputs in the book checkout. These include the built site, generated figures and manifests, PDF output and published PDF copies, copied JavaScript dependencies, search and link caches, and MecMath MetaPost intermediates. It preserves tracked files and `node_modules`. Run `npm run book:release` to regenerate downloads.

## Review and roll out an update

From Bindery, install Python's jsonschema package and use the same npm version as the books. By default Quire looks beside Bindery. Supply `--root /path/to/books` to choose another parent. Repeat `--book` to select several repositories.

```sh
scripts/quire eleventy audit --ci
scripts/quire eleventy sync --book astronomy --json
scripts/quire eleventy sync --book astronomy --apply
scripts/quire eleventy sync --book astronomy --ci
```

The preview reports installed and target versions, proposed files and conflicts. Only `sync --apply` writes changes. A changed managed file blocks the update for that book. Compare it with the last committed snapshot and move any intentional customization into a local adapter or the Bindery template before retrying.

- Edit [reader sources](../packages/eleventy-reader) for shared navigation, search and icons. Keep the existing public asset URLs. Edit [build tools](../packages/eleventy-tools) for vendor copying, index serialization, site verification and PDF orchestration.
- Bump the affected package version. Quire runs `npm pack` with lifecycle scripts disabled and records the archives as file dependencies with SHA-512 integrity in each lockfile. The two shared packages use the book's installed tools. Keep them free of additional install-time dependencies unless the lockfile generator also changes.
- Edit [templates and profiles](../config/eleventy) for setup and workflows. Keep source parsing, macros, content checks, search extraction, print templates and branding in the book. The Markdown CI workflow also stays local.
- Test one book per affected family. Reinstall with `npm ci`, run `npm run book:check`, compare routes, anchor IDs and search records, then test the release for PDF consumers. Run the browser checks below before updating the rest.
- Commit package archives, manifests, lockfiles and generated files together in each book. To roll back, revert the corresponding book commit and reinstall. Revert the Bindery change as well if the rollout is being withdrawn across the fleet.

## Check the reader

In Bindery run `npm ci --ignore-scripts` and `npx playwright install chromium`. Use a completed subpath build for these tests.

```sh
node scripts/eleventy-browser.mjs ../astronomy ../classicalMechanics ../college-physics-textbook
node scripts/eleventy-worker-test.mjs ../astronomy ../classicalMechanics ../college-physics-textbook
node --test scripts/tests/eleventy-tools.test.mjs
python3 -m unittest scripts.tests.test_eleventy
```

The browser test uses local files and delays reader startup. It checks keyboard search, the result destination, theme persistence and narrow-screen navigation. The worker test simulates installation and activation, checks precache files and ensures cleanup leaves unrelated caches intact. The weekly fleet workflow runs these checks and compares each committed book with Bindery. Book CI also validates the local snapshot independently.

## Add a book

1. Add an active Eleventy entry in [the catalog](../structure/repos.json) with the repository name, site URL, `npm ci`, `npm run book:check` and `_site`. Run `scripts/check-repos-catalog.sh`.
2. Start with a book from the same family. Use one source marker, either `.gitmodules`, `chapter-print.njk` or `SUMMARY.md`. Match the profile's math, vendor, volume and PDF inputs. Pair any figure converter with a prebuild command. Add a new profile and validation tests if those assumptions do not fit.
3. Set the book's path prefix and root-host behavior, call `addReader` in the Eleventy config, exclude `.bindery` in `.eleventyignore`, scope the service worker and pass extracted search records to `writeIndex`. Remove local copies of shared reader assets. Preserve source licenses and attribution.
4. Preview sync. For an existing site, review and migrate conflicting commands or workflows before adopting the generated files. Apply sync, build from a fresh clone and test both the normal path and any root-host deployment.
5. Regenerate the matrix with `scripts/quire eleventy matrix > doc/eleventy-inventory.md` from a complete fleet checkout. Check the audit and review the book and Bindery diffs separately.
6. After publication, compare the deployed revision with the intended commit. Open the home page and a chapter, follow a search result and check a PDF download where offered.

## Migration measurements

Local measurements on December 30, 2026. Baseline time covers the original asset preparation, HTML build, search and available verification with dependencies already installed. Fresh time includes a locked install, available lint and family tests, HTML verification and a second root build for CNXML and Markdown. It includes cold figure conversion for MecMath. Vector Calculus was timed on the successful cold retry after the MetaPost fix. Parallel workloads varied, so these timings are for planning local runs. PDF generation is separate.

| Repository | HTML routes | Search records | Converter warnings | Baseline seconds | Fresh seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| astronomy | 203 | 199 | 0 | 3 | 16 |
| calculus-bundle | 169 | 163 | 1752 | 7 | 37 |
| classicalMechanics | 79 | 64 | 0 | 3 | 7 |
| college-physics-bundle | 571 | 566 | 1020 | 8 | 31 |
| college-physics-textbook | 285 | 284 | 0 | 4 | 24 |
| differentialEquations | 108 | 90 | 8 | 17 | 27 |
| electromagneticsVolOneTextbook | 159 | 132 | 0 | 15 | 25 |
| electromagneticsVolTwoTextbook | 127 | 97 | 0 | 8 | 12 |
| mecmath-elementary-calculus | 81 | 53 | 7 | 133 | 242 |
| mecmath-trigonometry | 52 | 33 | 0 | 66 | 117 |
| mecmath-vector-calculus | 54 | 35 | 2 | 43 | 100 |
| university-physics-bundle | 344 | 338 | 0 | 6 | 19 |

The HTML-only comparison covers route names, sorted IDs within each page and stored search records. PDF releases can add download links and searchable text. The existing source converter warnings remain visible in build logs. No source chapters were changed.
