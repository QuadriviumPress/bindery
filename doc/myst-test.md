# Test a change

```sh
scripts/quire myst check --changed
scripts/quire myst check --book atomicPhysicsForEveryone --level extended
scripts/quire myst check --all --level comprehensive --dry-run
```

| Level | Scope |
|---|---|
| quick | Shared verification and structural checks including links, labels and figures |
| standard | Book tests, strict HTML with link checking, offline installation and site checks |
| extended | Standard plus available figure, interaction, visual, audio and notation suites and Chromium reader tests |
| publication | Available export builds and smoke tests and the local deployment build |
| comprehensive | Extended and publication, supported media regeneration checks and a live comparison with HEAD |

Auto uses standard unless change selection identifies prose alone (quick), visual
or media changes (extended), or print and export changes (comprehensive).
Use standard before submitting a prose edit. Install Chromium with
`npx playwright install chromium` from Bindery. Install the edition's figure and print
dependencies before requesting those checks. The browser suite checks keyboard focus,
navigation, search, interactions and offline use. The weekly fleet job and extended checks fail on visible label mismatches or
content outside landmarks in the sampled chapter and after navigation. Other axe
findings from the sampled chapter are advisory and need human review. [Site checks](myst-site-checks.md)
describe the output budgets. Use [live verification](myst-publish.md) after publication.

## Mobile Lighthouse audits

Run from Bindery after `npm ci` and `npx playwright install chromium`. Set
`CHROME_PATH` to select another Chrome executable. The default live audit
covers one chapter per published profile and a homepage control. Keep the
slugs in `config/myst/lighthouse.json` stable across measurements.

```sh
npm run myst:lighthouse
npm run myst:lighthouse -- --runs 3 --out lighthouse-results/live modernPhysics beginningStatistics
npm run myst:lighthouse -- --local .. --runs 3 --out lighthouse-results/local modernPhysics beginningStatistics
```

Local mode expects each book at `ROOT/BOOK/_build/html`, built with
`BASE_URL=/BOOK`. It serves each output on a temporary loopback port with
gzip. For a different deployed host, use `--origin https://example.org`.
Each run starts a fresh browser. Runs are serial because Lighthouse shares
timing state in a Node process. Each output directory receives full HTML
and JSON reports plus `summary.json`. Use a new directory for each revision.
A redirect, unsuccessful page or missing score fails the command.

Use the median of three runs per page when comparing changes. Compare like
hosts and builds. Scores on a local server do not predict GitHub Pages latency.
Check the HTML report for missing assets, console errors and layout shifts.
See the [initial fleet measurements](myst-lighthouse-baseline.md).

### Reader checks after a theme update

The PWA build sizes local images, reserves mobile outline space, and marks
embedded frames lazy in generated HTML. Later chapter figures are also lazy,
and the theme's figure preloads are dropped except for the logos and the first
content image. A `beforeprint` handler marks images eager so print still
includes offscreen figures. The shared theme adapter also updates
the pinned client renderer so in-app navigation keeps lazy loading. It matches
the known MyST loader before suppressing automatic Thebe startup on static
books. Unknown loaders retain the default behavior. Notebook configuration or
outputs keep the normal runtime and blocking widget styles. Static books never
render those widgets, so their two CDN stylesheets are marked `disabled`. The
links stay in the page because React matches them while hydrating.
KaTeX 0.15.2 CSS and woff2 fonts are copied into the site and the matching
theme loader is pointed at those local files, with `font-display: swap`.
Only pages with rendered math preload the main KaTeX font.
Long chapters also defer late, math-heavy exercise lists and display equations
with `content-visibility: auto`; print media and browser find reveal them.
When a page's React Router flight payload is at least 50 KB, the PWA pass
stores it as text in `qp-react-stream.txt` beside the page and fetches it, so
the browser never compiles it as a script. The stream closes only after the
payload is enqueued. The URL carries a content hash so a new page never loads
an older payload. An unknown payload format stays inline. A failed download is
retried for about 30 seconds. After that the static page stays readable.
Module preloads get `fetchpriority="low"` so CSS, fonts and the first figure
download before the theme's JavaScript.

After changing the pinned theme, test a fresh build with `npm run myst:browser`
and inspect Lighthouse network requests for Thebe. Check that the outline
toggles by keyboard, embeds load when scrolled into view, deferred long-chapter
content scrolls and prints, and search, offline navigation and interactive
content continue to work. If a book adds executable content, verify a real cell
before publishing.
