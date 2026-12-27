# MyST site checks and web photographs

The 2.1 starter includes the [shared package](myst-drift.md#shared-verifier-and-offline-tools).
All current MyST books run site checks. Photo conversion is optional.

## Adopt the site checker

1. Copy `scripts/check-site.mjs` from the starter. Create
   `scripts/site-check.json` with the settings appropriate for the book.
   Include a searchable page or the required assets for an asset-only profile.
2. Append ` && node scripts/check-site.mjs` to both npm commands, `build`
   and `check`. Include it in any deployment command that bypasses them.
3. Set `siteCheck` to true in the book's [profile](../config/myst/profiles.json).
   Keep command exceptions as the original command before the shared suffix.
   Record custom deployment commands in full.
4. Run both commands and check Bindery with `python3 scripts/myst_drift.py --ci`.
   Review the asset count on a clean build before choosing a budget.

For example, a book with animations and a separate answer key could use

```json
{
  "staticDirs": ["animations"],
  "required": ["animations/lib/animlib.js"],
  "maxWebBytes": 40000000,
  "maxExportBytes": 100000000,
  "search": {"introduction": true, "answer-key": false}
}
```

The checker resolves MyST's public.json entries under `_build/html/build/`.
For themes that use `_build/html/_public/`, it reads `_build/site/public.json`
and checks the files in the deployed `_public/` directory.
List directories served directly under the site root in `staticDirs`.
Use `staticFiles` for individual root files such as the Physics of Music audio player.
Modern Physics uses directory checks for animations and H5P, whose duplicate build copy
is removed by its installer. Hidden H5P development files and language
templates omitted by the theme are skipped. Required paths must be listed,
present and nonempty. The checker counts each deployed path once. PDF, DOCX and EPUB files
in the manifest or under the published `exports/` directory count toward
`maxExportBytes`. Other manifest files count toward `maxWebBytes`.
The optional `maxBytes` still limits the sum. Theme bundles outside the
manifest are excluded. A budget measures published files, not page traffic.

For new books, measure a clean build with representative exports. The initial
web limits allow 25 percent growth rounded up to a decimal megabyte.
Export limits allow for editions that are available only in deployment.
Review large changes before raising either limit.
Incremental builds can retain stale files. The service worker caches visited
resources, so this check cannot establish what a particular device has cached.

Search expectations use final page slugs. Set `searchable: false` on the
corresponding TOC entry to keep a page accessible but out of search. Check
both an included and an excluded page. Dynamics keeps the answer appendix
linked from the exercises. Search exclusion provides no access control.

## Prepare photographs

Copy `scripts/web-photos.mjs` from the starter and set `webPhotos` to true
in the profile. With the pinned Sharp dependency installed, run
`node scripts/web-photos.mjs images/example.jpg`. This refreshes a sibling
AVIF at quality 60 and a maximum width of 1600 pixels, honoring orientation.
Retain the JPEG, license, source and checksums. Review details at phone and
desktop widths and keep print-compatible assets available to export tools.
General Chemistry checks a separate 250 kB limit for the two photographs
in Figure 11.18. Keep diagrams in vector form where possible.

## Authoring and exports

The starter's second chapter shows a grid inside a single figure and a
prediction card. Give each panel alternative text. Preserve source numbering
in imported books. Check the rendered card since book-theme may drop its
class. Modern Physics uses a narrowly scoped heading selector and translates
cards to a bold title and paragraph for print. Limit known renderer warnings
to affected paths and check the bibliography in exported editions.
