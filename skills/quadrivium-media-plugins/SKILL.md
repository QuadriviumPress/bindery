---
name: quadrivium-media-plugins
description: How locally-authored MyST media directives ({animation}, {audio}, {video}, {h5p}) are built -- the shared iframe-plus-fallback architecture, the BASE_URL/SITE_ROOT gotcha, and how to add a new looping animation or embed a curated video. Read before writing a new plugins/*.mjs directive or debugging a broken embed on Pages.
---

# Locally-authored media plugins

`{simulation}` / `{openlyceum}` / `{phet}` (see
[`quadrivium-myst-directives`](../quadrivium-myst-directives/SKILL.md)) embed *someone else's*
interactive content. `{animation}`, `{audio}`, `{video}`, and `{h5p}` are the sibling family for
media the book itself owns or curates -- a locally authored looping figure, a synthesized audio
clip, a curated YouTube/Vimeo explainer, a self-hosted H5P question (see
[`quadrivium-h5p-activities`](../quadrivium-h5p-activities/SKILL.md) for that one specifically).
`{animation}`, `{video}`, `{h5p}` and the simulation directives come from the shared
[`@quadriviumpress/myst-media`](../../packages/myst-media/README.md) package. `{audio}` is
local to `physicsOfMusic/plugins/audio.mjs`, the only book that uses it.

## The iframe-plus-fallback shape

MyST's `iframe` node is rendered by the website theme and nothing else -- PDF (tex/typst),
DOCX, and plain Markdown output have no iframe support at all. Every directive in this family
therefore emits an `iframe` **and** a plain `image` as sibling children of one `figure`, and lets
CSS/the export pipeline pick one:

| Output | What survives |
|---|---|
| HTML site | the live iframe; the book stylesheet hides the fallback image |
| Printed web page | CSS flips it: iframe hidden, fallback image shown |
| PDF (tex/typst) | `export.mjs` from `myst-media` drops the iframe node; `\includegraphics`/`#image` of the fallback |
| DOCX | iframe unsupported; the fallback image lands |
| Markdown export | the fallback becomes the `{figure}` argument |

A directive's fallback is not optional decoration -- it's what most export formats actually
ship. `{animation}` falls back to an existing static SVG (`:figure:`, or `images/<id>.svg` by
convention); `{video}` falls back to a poster image derived from the video id (YouTube) or
supplied explicitly (`:poster:`, required for Vimeo, since its thumbnail needs a network oEmbed
call the build can't make); `{h5p}` falls back to the question text itself (see
`quadrivium-h5p-activities`).

## BASE_URL / SITE_ROOT

Distinguish URLs that MyST resolves as source files from URLs passed through
to the browser. `physicsOfMusic/plugins/audio.mjs` demonstrates both:

- Caption `link` nodes and fallback images use project-root source paths,
  such as `/audio/clip.mp3` and `/images/wave.svg`. MyST finds the file and
  applies the deployment prefix when writing its asset URL. Do not prepend
  `/<repo>` to these source paths: that directory does not exist on disk,
  and strict link checking will report the clips as unresolved.
- Iframe `src` values are browser URLs that MyST does not rewrite. Prefix
  local players and their local asset URLs with `SITE_ROOT`; e.g.
  `/<repo>/audio-player.html`. Assets copied through `project.static_files`
  must retain the paths the player expects.

Bindery's reusable CI/deploy workflows set `BASE_URL=/<repo>` for the entire
job. Normalize it for browser-facing paths:

```js
const rawBaseUrl = process.env.BASE_URL || '/';
const SITE_ROOT = rawBaseUrl === '/'
  ? ''
  : `/${ rawBaseUrl.replace( /^\/+|\/+$/g, '' ) }`;
const PLAYER_URL = `${ SITE_ROOT }/audio-player.html`;
const AUDIO_ROOT = '/audio'; // Source link resolved by MyST, not iframe src.
```

Inspect each emitted node type before applying a base-path fix; blanket
prefixing every URL broke the audio caption links even while the player worked.

**The gotcha that broke every one of these plugins at least once:** the constant is computed
*once, at module import time*. Bindery's `verify`/`check` pre-build step runs with
`BASE_URL=/<repo>` already set (the same job env as the real deploy), so a test file that just
`import`s the plugin and asserts root-relative URLs (`/audio/...`) passes locally and fails on
every push to main -- it silently imported the plugin *after* BASE_URL was already poisoned by
whatever ran first in the same test process. Fix, used consistently across
`tests/{audio,h5p-plugin,media-plugins}.test.mjs`:

```js
// Bindery sets BASE_URL for deploy/CI. Load the default cases with it cleared,
// and add a case that re-imports with the deployment base path set -- the
// behaviour that broke was untested.
const savedBaseUrl = process.env.BASE_URL;
delete process.env.BASE_URL;
// ... import/require the plugin fresh, assert root-relative URLs ...
if (savedBaseUrl === undefined) delete process.env.BASE_URL;
else process.env.BASE_URL = savedBaseUrl;
```

Then add a second test that sets `process.env.BASE_URL = '/repoName'` before a fresh import and
asserts the prefixed form -- that's the actual deploy-time behavior, and it's the case that was
untested when this broke.

## Adding an animation

1. Author the looping figure as a standalone HTML page under `animations/<id>.html` (canvas or
   SVG, no external deps beyond what the page inlines).
2. Provide a static fallback: an existing chapter SVG, or a new one under `images/`.
3. Embed it:

   ````markdown
   ```{animation} ch05-building-a-sawtooth
   :figure: /images/ch07-fourier-synthesis.svg
   :label: fig:ch07-fourier-synthesis
   :alt: Successively larger sums of sinusoidal harmonics approach a sharply localized sawtooth waveform.

   Caption prose here -- this is the figure caption in every output, not just a description of
   the animation.
   ```
   ````
4. The theme's default iframe aspect ratio (~16:10) fits most figures; a wider single-panel plot
   needs a matching rule added to the book stylesheet, same as `{simulation}`.

## Embedding a video

```{video} https://www.youtube.com/watch?v=pTn6Ewhb27k
:video-title: Why No One Has Measured The Speed Of Light
:label: fig:ch01-speed-of-light-video
:alt: An explainer walks through one-way versus two-way light-speed measurements and the role of clock synchronization.

Caption prose connecting the video to the surrounding section -- not a restatement of the title.
```

- YouTube and Vimeo only (`youtube.com`, `youtu.be`, `*.youtube-nocookie.com`, `vimeo.com`,
  `player.vimeo.com`); the website embed uses the privacy-conscious `-nocookie` player.
- YouTube's poster is derived from the video id automatically. Vimeo has no stable
  thumbnail-by-id URL, so its directive **requires** an explicit `:poster:`.
- Before adding a video, verify the credited channel against YouTube's oEmbed API
  (`author_name`), not a search-engine summary -- `modernPhysics` shipped several confidently
  wrong attributions from summary-only sourcing (see 66ad270, "Fix video attributions found
  wrong after oEmbed verification") before this became the rule. Record every embedded video in
  `SOURCES.md`'s video table: chapter, title, publisher, URL.
- `:label:`/`:alt:` are required for cross-referencing and accessibility, same as any other
  figure directive in the fleet.

## Borrowing this for a new book

The plugins are not in `opiniatedMystmdBookTemplate`, since most books do not need them. To add
one to a book:

1. Install the package with `npm install --save-dev --save-exact @quadriviumpress/myst-media`.
   Do not copy a plugin from another book.
2. List only the files the book needs under `project.plugins` in `myst.yml`, such as
   `node_modules/@quadriviumpress/myst-media/video.mjs`.
3. `{animation}` and `{h5p}` serve files from `animations/` and `.generated/h5p`. Add them to
   `project.static_files` so the build copies them unhashed.
4. Copy the `*-frame` and `*-placeholder` rules from `modernPhysics/plugins/simulation.css` into
   the book stylesheet, below the shared block. Without them the live item and its static version
   both appear.
5. If the book also builds PDF or DOCX (see
   [`quadrivium-print-exports`](../quadrivium-print-exports/SKILL.md)), list `export.mjs` last.

Change a shared plugin in `packages/myst-media` with a test, and release it as described in the
[drift guide](../../doc/myst-drift.md#releasing-a-package-update). A directive that only one book
uses can stay in that book's `plugins/` folder. Follow the `BASE_URL` reset pattern above in its test.

Don't add directives a book doesn't need: `{h5p}` in particular pulls in
a large vendored library tree (see
[`quadrivium-h5p-activities`](../quadrivium-h5p-activities/SKILL.md)) that's dead weight without
real questions behind it.
