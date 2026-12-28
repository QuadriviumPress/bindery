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
