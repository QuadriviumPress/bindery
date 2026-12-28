# @quadriviumpress/myst-media

MyST plugins shared by the [QuadriviumPress](https://github.com/QuadriviumPress)
textbooks. Each interactive item also has a static version for print and Word.

| Plugin | Provides |
|---|---|
| `simulation.mjs` | `{simulation}`, `{openlyceum}`, `{phet}` and `{phet-legacy}` |
| `animation.mjs` | `{animation}` for local canvas animations |
| `video.mjs` | `{video}` for YouTube and Vimeo |
| `h5p.mjs` | `{h5p}` for self-hosted activities |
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
