# @quadriviumpress/eleventy-tools

Build, verify and prepare releases of [QuadriviumPress Eleventy textbooks](https://github.com/QuadriviumPress/bindery/blob/main/doc/eleventy.md).
Run from a book with a generated `.bindery/book.json` and the matching npm scripts.
Use Node 26 and install the book's locked dependencies with `npm ci`.

| Book command | CLI | Purpose |
| --- | --- | --- |
| `npm run book:build` | `eleventy-tools build` | Prepare vendor files and build HTML and search |
| `npm run book:serve` | `eleventy-tools serve` | Prepare assets and run the development server |
| `npm run book:verify` | `eleventy-tools verify` | Check existing output and search destinations |
| `npm run book:check` | `eleventy-tools check` | Audit managed files, build and verify |
| `npm run book:release` | `eleventy-tools release` | Check the site, then generate, rebuild and verify downloads for PDF books |

Run `eleventy-tools --help` for the underlying vendor, search and PDF commands.
The book supplies Eleventy, MiniSearch and the family-specific dependencies.
Converted books use Cheerio and MathJax. PDF builds need Playwright with Chromium.
Markdown books supply their own indexer and PDF generator.

The JavaScript exports include `verifySite` and `writeIndex`. Import `configureBook`
from `@quadriviumpress/eleventy-tools/config.js` and catalog details from
`@quadriviumpress/eleventy-tools/book.js`.
