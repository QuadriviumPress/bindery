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

The books use the same `eleventy-tools` CLI. Run `npm exec -- eleventy-tools --help` after installation to list its commands. The CLI calls the book's `build`, `serve` and `verify` scripts, so keep those as local entry points. Pointing them back to the corresponding CLI commands would recurse. The standalone `book:audit` and `book:clean` scripts also work before installation.

The check verifies the local snapshot, prepares vendor files, builds HTML and search, runs local assertions and checks every search destination. The server uses port 4000. Run the check again after editing content to refresh search. For a quick inspection use `npm run book:audit` for managed inputs or `npm run book:verify` for existing output.

Run `npm run book:release` to prepare `_site` locally. For PDF books install Chromium first with `npx playwright install chromium`. College Physics also requires qpdf. A temporary loopback server serves the first build to the local printer. The release checks that all expected downloads are fresh, copies them to the asset directory, rebuilds the site and verifies the published files. College Physics assembles each chapter in summary order and preserves section pagination. After removing or renaming a chapter, run `npm run book:clean` before rebuilding to avoid publishing stale files.

Preview cleanup with `npm run book:clean -- --dry-run`. The command uses Git to remove only ignored build outputs in the book checkout. These include the built site, generated figures and manifests, PDF output and published PDF copies, copied JavaScript dependencies, search and link caches, and MecMath MetaPost intermediates. It preserves tracked files and `node_modules`. Run `npm run book:release` to regenerate downloads.

## Where shared code lives

Each file has one source. Choose the first place that fits.

| Place | Use it for | How a book gets it |
| --- | --- | --- |
| [Catalog](../structure/repos.json) | Site URL, path prefix, repository, source title, author and license | `.bindery/book.json`, read through `eleventy-tools/book.js` |
| [`eleventy-reader`](../packages/eleventy-reader) | Viewer, search interface, `theme.css`, `print.css` and other browser files | `addReader` in `eleventy.config.js` |
| [`eleventy-tools`](../packages/eleventy-tools) | Eleventy settings, search indexing, chapter PDFs and OpenStax site checks | Package scripts and imports |
| [`config/eleventy/files`](../config/eleventy/files) | Templates, converters, tests and settings that must exist in the repository | Copied by `quire eleventy sync` |
| The book | Metadata, macros, branding, expected counts and code used by one book | Edited in place |

The folders under `config/eleventy/files` are layers. Every book gets `all`. CNXML and LaTeX books also get `converted` and their family folder. The `groups` in [`profiles.json`](../config/eleventy/profiles.json) add folders for books with a common parser or publisher. Adding a file to a layer makes it managed. A path may appear in only one layer that applies to a book.

Settings that vary between books in a layer belong in `_data/site.js` or `lib/config.js`, so the shared file can stay identical. Expected page counts for OpenStax books are in `scripts/verify-build.js`.

An audit of several books fails when an unmanaged source file is identical in two of them. Move the file to a layer. If the copies are meant to diverge, add the path to `independent` in `profiles.json`.

To share a file that already exists in several books, compare the versions first. Put the chosen version in a layer, copy it over the local versions and run `sync --apply`. Sync stops rather than overwrite an unrecognized version. Compare the built pages and search index before and after.

## Release the npm packages

The shared packages are `@quadriviumpress/eleventy-tools` and `@quadriviumpress/eleventy-reader`. Run these commands in Bindery using Node 26 and npm 11.20.0.

```sh
npm run eleventy:packages
npm run eleventy:audit
npm run eleventy:sync -- --book astronomy --json
```

The first command tests both packages and compares the current versions with npm. It fails if a published version differs. For a new version it previews the archive. The other commands run Quire's fleet audit and sync preview. None publishes a package or writes to a book.

For the first public release, a maintainer with access to the npm scope can run the following from the tested Bindery revision. These commands publish to npm.

```sh
scripts/release-package.sh eleventy-tools --publish
scripts/release-package.sh eleventy-reader --publish
```

Configure each package's trusted publisher for `QuadriviumPress/bindery` and [`publish-eleventy.yml`](../.github/workflows/publish-eleventy.yml). Set the repository variable `PUBLISH_ELEVENTY` to `true` to release package changes on pushes to `main`. The workflow also supports manual dispatch from `main`. It skips identical versions. Bump only the package that changed.

Books initially use local archives. After both versions are public, preview and apply the move to exact registry versions, starting with one book per family.

```sh
npm run eleventy:sync -- --registry --book astronomy --json
npm run eleventy:sync -- --registry --book astronomy --apply
npm run eleventy:audit -- --book astronomy
```

The preview works offline. Apply checks both published SHA-512 integrity values against the local archives before changing a book. It updates the lockfile and snapshot and removes only the two unmodified managed archives. Modified archives block migration. Subsequent syncs keep the book on npm without requiring `--registry`. Omit `--book` to select the full catalog. Reinstall with `npm ci` and test before committing each book.

## Review and roll out an update

From Bindery, install Python's jsonschema package and use the same npm version as the books. By default Quire looks beside Bindery. Supply `--root /path/to/books` to choose another parent. Repeat `--book` to select several repositories.

```sh
scripts/quire eleventy audit --ci
scripts/quire eleventy sync --book astronomy --json
scripts/quire eleventy sync --book astronomy --apply
scripts/quire eleventy sync --book astronomy --ci
```

The preview reports installed and target versions, proposed files and conflicts. Only `sync --apply` writes changes. A changed managed file blocks the update for that book. Compare it with the last committed snapshot and move any intentional customization into a local adapter or the Bindery template before retrying.

- Edit [reader sources](../packages/eleventy-reader) for shared navigation, search and icons. It also holds the theme and print styles. Edit `theme.css` only. The OpenStax version is derived from it. Keep the existing public asset URLs. Edit [build tools](../packages/eleventy-tools) for Eleventy settings, vendor copying, search, site verification and PDF output.
- Bump the affected package version. Quire runs `npm pack` with lifecycle scripts disabled and records SHA-512 integrity in each lockfile. For registry books, publish the package before applying version updates. The two shared packages use the book's installed tools. Keep them free of additional install-time dependencies unless the lockfile generator also changes.
- Edit [templates and profiles](../config/eleventy) for setup and workflows. Edit [shared files](../config/eleventy/files) for templates and the OpenStax, Electromagnetics and MecMath converters. Keep macros, content checks and branding in the book. The Markdown CI workflow also stays local.
- Test one book per affected family. Reinstall with `npm ci`, run `npm run book:check`, compare routes, anchor IDs and search records, then test the release for PDF consumers. Run the browser checks below before updating the rest.
- Commit manifests, lockfiles, generated files and any local package archives together in each book. To roll back, revert the corresponding book commit and reinstall. Revert the Bindery change as well if the rollout is being withdrawn across the fleet.

## Check the reader

In Bindery run `npm ci --ignore-scripts` and `npx playwright install chromium`. Use a completed subpath build for these tests.

```sh
node scripts/eleventy-browser.mjs ../astronomy ../classicalMechanics ../college-physics-textbook
node scripts/eleventy-worker-test.mjs ../astronomy ../classicalMechanics ../college-physics-textbook
npm test --prefix packages/eleventy-tools
npm test --prefix packages/eleventy-reader
python3 -m unittest scripts.tests.test_eleventy
```

The browser test uses local files and delays reader startup. It checks keyboard search, the result destination, theme persistence and narrow-screen navigation. All CNXML and LaTeX books use one service worker and offline page. The worker test simulates installation and activation, checks precache files and ensures cleanup leaves unrelated caches intact. The weekly fleet workflow runs these checks and compares each committed book with Bindery. Book CI also validates the local snapshot independently.

## Add a book

1. Add an active Eleventy entry in [the catalog](../structure/repos.json) with the repository name, site URL, `npm ci`, `npm run book:check` and `_site`. Run `scripts/check-repos-catalog.sh`.
2. Start with a book from the same family. Use one source marker, either `.gitmodules`, `chapter-print.njk` or `SUMMARY.md`. Match the profile's math, vendor, volume and PDF inputs. Pair any figure converter with a prebuild command. Add a new profile and validation tests if those assumptions do not fit.
3. Call `addReader` and return `configureBook` in the Eleventy config. Read URLs from `eleventy-tools/book.js` in `_data/site.js` and set the title, keywords, theme color and attribution there. Add the book to any matching group in `profiles.json`. Remove local copies of shared files. Preserve source licenses and attribution.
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
