# Preserving MyST editions

## Find candidates

From Bindery, run `scripts/quire myst cruft` for a count across the template
and all book profiles. Pass an output directory outside the book checkouts
to write `inventory.csv`, `candidates.csv` and `duplicates.json`.

```bash
scripts/quire myst cruft ../reports/current
scripts/quire myst cruft ../reports/committed --ref HEAD
scripts/quire myst audit
```

The default scan reads tracked and nonignored new files, omitting deletions.
Use a common ref for committed bytes, including files transformed by checkout
filters. Gitlinks have an object ID and zero local bytes. Duplicate sizes count
uncompressed copies, including files that serve distinct roles. Filename
mentions are hints. Inspect TOC entries, asset ledgers, figure generators,
dynamic imports, print exports and published pages before retiring an asset.
The inventory never deletes files.

The `print_for` column links a JPEG to a referenced AVIF in the same
directory. Audio lists, animation IDs and literal Python figure names can select SVGs.
Check explicit placeholders separately. Exact matches to managed files are retained.
Editable notation, artwork and Pages bundles under `assets/graphics/` are source material. Standalone rendered images remain reviewable.
Preserve figure sources, including files that only the
original edition's conversion tools read.

The weekly compliance job runs the fleet audit. In addition to tracked build
output and shared configuration, it checks source ledgers, [pinned inputs](../config/myst/preserved-inputs.json),
loose copies of archived HTML, generated chapter reviews and H5P development
documentation. Investigate mismatches before changing a pin. A source upgrade
should record its upstream revision, license and new checksum alongside the
conversion changes. The [history index](myst-history.md) records archived work
and outstanding follow-up.

## Restore the December 2026 reference

The [catalog](../config/myst/reference-20261229.json) pins the book commits,
source ledger hashes, local provenance records, Git bundles and web archives.
The frozen capture is stored outside Git in the local directory
`~/QuadriviumPress-references/myst-20261229`. The reference tag in each book
is `myst-reference-20261229`. The tags are on GitHub. The archives remain local.
The SHA-256 of the reference checksum list is
`829a6a6d1ce41321391244f622d022deac6d0edaec4c53776d4b829e00165473`.

```bash
cd ~/QuadriviumPress-references/myst-20261229
sha256sum --check --quiet SHA256SUMS
book=modernPhysics
git clone -b myst-reference-20261229 "books/$book/source.bundle" restored-book
mkdir restored-web
tar --zstd -xf "books/$book/html.tar.zst" -C restored-web
```

Use empty destinations. Serve the restored web files at the original book
base path. Per-book evidence includes source ledgers and conversion records.
Supplemental archives hold selected local conversion inputs. The two CNX
submodule pointers in Understanding Music Theory identify separate commits.
The source exports in that book are included. Citations to external works
and live simulation embeds may require separate access.

The local images in `books/BOOK/screens` can be passed to
`test-myst-layout.cjs --baseline` with a separate output directory. They
are separate from the approved release screenshots used by CI.

## Preserve original inputs

Beginning Statistics and the two chemistry books with HTML importers read
`source/originals.zip` directly. It contains the index and combined HTML
pages. Retain the manifest, credits, replacements and conversion scripts.
The importer takes the full original checkout with assets and writes the
archive before updating the manifest. Check the page hashes and run
`npm run verify` after reimport. The Dynamics edition still includes its
active 2025 source PDF. Earlier editions have commit-pinned links.

## Maintain H5P

Modern Physics and Physics of Music ship identical offline copies of
`h5p/runtime-v1.zip`. The archive is the prepared 16-library catalog.
The shared staging code verifies its digest before unpacking. Handwritten
content and additional library packages remain book-owned. Select new IDs
for handwritten activities. Generated reviews are prepared in a temporary
directory and published under the existing URLs. Quantum Mechanics stages
the player and accepts self-contained activity packages.

For a runtime update, prepare and inspect a single catalog with the shared
MyST media tools. To reproduce version 1, restore the tagged Modern Physics
checkout and run `npm ci` and `npm run h5p:prepare` there. From Bindery run

```bash
python3 scripts/pack_h5p.py /path/to/restored-book/.generated/h5p/libraries runtime-v1.zip
```

Use the same reviewed archive for both books. Preserve license notices.
For a new version update the archive name and digest in the shared
`quiz-runtime.mjs`, inventory pins and tests. Sync the owned scripts,
run the quiz checks, prepare and build both books, and verify the published
activities, chapter fallbacks where present and offline reader.

See the [January 2027 functional audit](myst-functional-audit.md) for the disposition of the file review and follow-up tests.
