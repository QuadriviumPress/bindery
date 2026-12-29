# MyST baseline

The [machine-readable contract](../config/myst/baseline.json) supplies pins and command defaults. See the [drift audit guide](myst-drift.md) and [fleet inventory](myst-inventory.md).

Shared tooling and presentation contract for every QuadriviumPress MyST book.
Structural rules that apply to every repo still live in [`../CONVENTIONS.md`](../CONVENTIONS.md).
Start a new book from [`opiniatedMystmdBookTemplate`](https://github.com/QuadriviumPress/opiniatedMystmdBookTemplate),
then record any extra scripts in that book's `AGENTS.md`. The template is the
package.json implementation of this contract. Do not keep a second copy here.

`scripts/check-repo-compliance.sh` fails a MyST repo that drifts from the
tooling rules below.

## package.json

Top-level keys, always present and in this order:

1. `name`
2. `version` (`1.0.0` unless the book already publishes another version)
3. `private` (`true`)
4. `description`
5. `license` (SPDX id; the template uses `MIT` for starter code)
6. `packageManager` (`npm@11.20.0`)
7. `engines` (`node` `>=26`, `npm` `>=11 <12`)
8. `scripts`
9. `devDependencies`

Optional keys may follow, only in this order: `dependencies`, `keywords`,
`repository`, `bugs`, `homepage`, `overrides`. Name every optional key in
`AGENTS.md`.

`mystmd` is an exact `devDependencies` pin at `1.15.0`. The [shared package](myst-drift.md#shared-verifier-and-offline-tools) requires `sharp` at `0.35.6` and `yaml` at `2.9.1` in each book. The shared optional packages `fflate`, `jsdom` and `vexflow` also use exact pins from the contract. DevDependency order is
`mystmd`, `sharp`, `yaml`, then any other packages alphabetically.

The Node major in `.nvmrc` and `.node-version` matches the engine floor
and both reusable workflow defaults.

## Infrastructure

Each book calls Bindery for CI and Pages. The template supplies both callers.
[Book profiles](../config/myst/profiles.json) declare the inputs that differ.
CI runs `npm run check` and Pages runs `npm run deploy`. The CI caller sets
`run-tests` to false because `verify` runs `npm test` once when a book has a suite.
Deployment must retain verification, the book's HTML build and offline setup.
Books with root `requirements*.txt` files include the shared pip update block
in addition to the template's npm and GitHub Actions updates.

## Scripts

These five names exist in every book. Bindery generates the command bodies. A different one needs a dated
[exception](myst-drift.md#keep-exceptions-temporary) in Bindery and a note in `AGENTS.md`.

- `start` — `myst start`
- `build` — `myst build --html && myst-tools pwa` when the book has the PWA step
- `verify` — `myst-tools verify && myst-tools structure`, then the [book's own checks](myst-drift.md#shared-verifier-and-offline-tools). Put checks that only one book needs in `check:project`, and leave links, labels, images and fences to the shared command.
- `check` — `npm run verify && myst build --html --strict --check-links && myst-tools pwa`
- `deploy` — `npm run verify && myst build --html --strict && myst-tools pwa`, except for [export books](myst-drift.md#site-coverage)
The starter and books with `siteCheck` append ` && myst-tools check-site` to build, check and deploy. See [site checks and web photographs](myst-site-checks.md) for adoption and configuration.

The [shared configuration](myst-drift.md#shared-configuration) keeps that check, and stops remote fetches from failing it. CI hosts
often answer 403, 404, or 5xx to the checker when the page is fine in a
browser, and doi.org's citation lookup fails intermittently. Every book
ignores those two cases. A book with its own `error_rules` repeats them:

```yaml
error_rules:
  - rule: link-resolves
    severity: ignore
    keys:
      - "{http,https}://**"
  - rule: doi-link-valid
    severity: ignore
```

Internal links and missing files still fail `--strict --check-links`.

Key order inside `scripts`:

1. `check:toolchain`, then `h5p:*`
2. `prestart`, `start`, `prebuild`, `build`, `precheck`, `verify`, `check`
3. other `check:*`
4. `test`, then `test:*`
5. `build:exports`, `build:pdf`, `build:chapters`, `build:docx`
6. any other names, alphabetically

Capability scripts (H5P, print exports, executable notebooks, notation, audio,
optics validation) stay in the book that needs them and are listed under
**Intentional differences** in `AGENTS.md`.

## AGENTS.md

Every MyST book has a root `AGENTS.md` with these headings:

- **Standard** — links here and to the presentation skill
- **Commands** — `start`, `build`, `verify`, `check`, plus extra scripts
- **Intentional differences** — extra package.json keys, extra scripts, layout, verifier, missing PWA
- **Presentation gap** — how exercises and callouts are marked up today

## Presentation

The [shared reading styles](myst-drift.md#reading-styles-and-layout-checks)
control screen typography, section headings, captions, tables, callouts,
exercises, focus indicators and narrow navigation. Keep book-specific CSS
below the managed section, including media sizing and print fallbacks.

New chapters follow [`../skills/quadrivium-myst-presentation/SKILL.md`](../skills/quadrivium-myst-presentation/SKILL.md).
The template sample chapters are the copy to imitate. Migrate existing chapters
in batches using the [editorial review](myst-drift.md#editorial-review).
Preserve numbering, working references, answer visibility and attribution.
Each book’s **Presentation gap** section records its remaining differences.

## Publishing with baseline 2.1

CI and deployment install a checksum-verified book theme from the shared
package after npm installation. For the same local build, start in a fresh
book checkout and run the following commands.

```sh
npm ci
bash node_modules/@quadriviumpress/myst-tools/install-theme.sh
npm run build
```

The installer refuses to replace a different cached theme. Move that
theme aside before switching revisions. Weekly fleet health deliberately
builds with upstream book-theme on a fresh runner and checks the hydrated
site. Review those results before advancing the revision and SHA-256 in
`packages/myst-tools/install-theme.sh`. Repack and synchronize the shared
package together with its version and baseline.

Modern Classical Mechanics limits execution to four concurrent notebooks.
CI and deployment cache only `_build/execute`. The key includes the runner
OS, installed Python packages, Python and Node versions, package lock,
MyST configuration, content, scripts and data. Extend the key if a notebook
starts reading new inputs outside these paths. Weekly builds execute from
scratch. Check both the rendered outputs and the cache messages after changes.

Keep `--strict --check-links` for local link failures. MyST still makes HTTP
requests when warnings are suppressed. Weekly fleet health also reports
external links in a separate Lychee job with a read-only token. Review its
summary for broken URLs, redirects and sites that block automated requests.

## Reader navigation and rendered checks in 2.2

Keep Book catalogue first in `site.nav`, linked to
`https://quadriviumpress.github.io/`. Follow it with Sources & Attribution
at `/sources`, then optional actions such as Image credits or Contribute.
Omit `logo_url` so MyST resolves the book home under its deployment prefix.
List `SOURCES.md` once at the top level of the website TOC with
`searchable: false`. Set `search.sources` to false in the site checker.
Use stable repository URLs for files that the site does not publish.
Keep explicit print article lists independent of the website TOC.

The `rendered` capability inserts `myst-tools rendered`
after HTML generation in both build and check. Both then install the offline
assets. The shared site check runs last.
