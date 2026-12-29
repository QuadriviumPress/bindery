# @quadriviumpress/myst-media

MyST plugins shared by the [QuadriviumPress](https://github.com/QuadriviumPress)
textbooks. Each interactive item also has a static version for print and Word.

| Plugin | Provides |
|---|---|
| `simulation.mjs` | `{simulation}`, `{openlyceum}`, `{phet}` and `{phet-legacy}` |
| `animation.mjs` | `{animation}` for local canvas animations |
| `video.mjs` | `{video}` for YouTube and Vimeo |
| `audio.mjs` | `{audio}` with a keyboard-accessible player, transcript and print figure |
| `h5p.mjs` | `{h5p}` for self-hosted activities |
| `reader-navigation.mjs` | Omits top-level `no-docx` blocks only for Word exports |
| `export.mjs` | Rewrites unsupported content for PDF and Word. It does nothing in website builds |

Install an exact version, then list the plugins a book needs in `myst.yml`.

```yaml
project:
  plugins:
    - node_modules/@quadriviumpress/myst-media/simulation.mjs
    - node_modules/@quadriviumpress/myst-media/export.mjs
```

The book stylesheet hides the static version on screen and supplies the
frame sizes. Simulations without a screenshot use
`images/simulation-placeholder.png`, or `images/social-card.png` if that is
missing.

Run `myst-prepare-h5p` in a book root with the `fflate` peer installed.
It resolves the libraries used by activities in `h5p/`, validates their
assets and stages the reader under `.generated/h5p/`.

Bindery synchronizes the browser runtime from `runtime/animlib.js` into each
animation book's `animations/lib/core/`. Keep `animations/lib/style.js` local.
It supplies COLORS, CYCLE, ROLES.primary and WIDTH.primary/guide. The stable
entry point remains `animations/lib/animlib.js`.

## Audio examples

Select `audio` in the media profile before `export`. Bindery stages
`runtime/audio-player.html` at the book root and includes the player and
`audio/` in the static files. Keep recordings and diagrams in the book.
A bare clip name resolves to `audio/<name>.mp3`. The player respects
`BASE_URL` and the figure and caption remain available in print.
