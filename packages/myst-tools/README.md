# @quadriviumpress/myst-tools

Shared verification, offline setup, publishing checks and reading styles for
the [QuadriviumPress](https://github.com/QuadriviumPress) MyST textbooks.

The package is written for those books and expects their layout. See the
[drift guide](https://github.com/QuadriviumPress/bindery/blob/main/doc/myst-drift.md#shared-verifier-and-offline-tools)
for how it is used and released.

Run from the book root. `myst-tools check-toolchain` compares Node, npm and
.nvmrc with the book's engines. `myst-tools fetch-exports SLUG [--single]`
retrieves complete artifact sets with a release fallback.
`myst-tools export-metadata write SLUG` records checksums and the Git revision.
Use `prepare SLUG` during deployment to annotate matching downloads.
The book's print adapters select its slug, templates and validation hooks for
the shared build script, Pandoc converter and PDF/Word fixture tests.

Run `myst-tools check-docx FILE.docx [...]` to check the Word document part
and fully decode each embedded image, one at a time. The Pandoc converter
runs this automatically after writing the requested output. Other exporters
can call `await checkDocx(path)` from `@quadriviumpress/myst-tools/check-docx`.
This complements archive integrity checks and book-specific checks for
expected figures, equations and other content.

## Print backends

Run `build-exports.sh SLUG REPOSITORY TARGET` for the two-edition TeX
pipeline. Use `build-exports.sh --notebook [pdf|docx|all]` for an executed
single edition with a local TeX-to-Word adapter. The Word build always
regenerates its intermediate TeX first.

For the single-edition XeLaTeX books, run `build-exports.sh --xelatex SLUG [pdf|docx|all]`.
The package prepares print images, adjusts generated TeX and sanitizes it for
Word. Each book supplies its own TeX-to-Word adapter. If an interrupted build
leaves a print snapshot, run
`python3 node_modules/@quadriviumpress/myst-tools/print-images.py restore`
from the book root before editing chapters.

Use `build-exports.sh --typst` for a site with native Typst and DOCX
exports. The backend prepares templates, restores a validated cache or runs
the book's pdf and docx scripts, then builds HTML, installs offline support
and checks download links. Use `--typst --prepare-print` to warm templates
before computing a cache key. The optional local script injection runs
after HTML generation. The copy-exports module copies only print paths
declared in myst.yml and requires all outputs for deployment.

## Offline reading

Every site build installs a scoped worker and indexes the local web edition.
Open **Offline reading** in the book sidebar over HTTPS or localhost. In browsers
with service workers, Cache Storage and Web Locks, the dialog shows the uncompressed
size and available storage when the browser provides an estimate. Select
**Download book** and keep the tab open until the save finishes. Installing the
app and saving the book are independent actions.

Open the dialog online to check for changes. **Update download** stages a second
copy before switching editions, so leave room for both. **Remove download**
clears the saved edition. Ordinary visited-page caching continues. Browsers
may evict site storage. External embeds, online computation and separate
PDF, DOCX and EPUB downloads are outside the offline edition.

For a local test, run the site's normal build with its Pages base path, save
the book, disconnect and open an unvisited chapter directly. Verify that a
failed update preserves it and that removing one book leaves other books intact.

Static editions omit the pinned theme's root Thebe JavaScript and CSS files
from offline saves when the optimizer confirms the notebook loader is guarded.
The files remain online. Notebook editions and unknown theme versions retain
the full runtime offline.
