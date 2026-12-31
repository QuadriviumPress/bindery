# QuadriviumPress `bindery`

Orchestration repository for the [QuadriviumPress](https://github.com/QuadriviumPress)
organization. Bindery owns the **operational** side of the org: the reusable CI/CD
workflows every book calls, the machine-readable repository catalog, cross-repo fleet
scripts, and the GitHub Pages book index. Modeled on
[OpenLyceum/Baton](https://github.com/OpenLyceum/Baton), which does the same job for
QuadriviumPress's sister org of interactive physics simulations -- see
[`CONVENTIONS.md`](CONVENTIONS.md) for what didn't (yet) come along for the ride.

> Community-health defaults (license, contributing, code of conduct, security policy,
> issue/PR templates, org profile) live in [QuadriviumPress/.github](https://github.com/QuadriviumPress/.github).
> **Content** license is different: each book adapts a different upstream work under that
> work's own terms, so it's documented per-repo -- see
> [`skills/quadrivium-attribution/SKILL.md`](skills/quadrivium-attribution/SKILL.md).

## Why a catalog instead of submodules

QuadriviumPress is 25+ book repos across two build formats (MyST, Eleventy), plus
a handful of `osbooks-*` repos that just hold raw OpenStax source as an upstream reference.
Each book deploys independently to its own GitHub Pages site; nothing needs a synchronized
whole-org checkout. [`structure/repos.json`](structure/repos.json) is the single source of
truth -- adding a repo there is all `clone-fleet.sh` needs to pick it up, with no submodule
pointer-bump commits to keep in sync.

## Contents

For Eleventy, see the [maintenance guide](doc/eleventy.md) and [capability matrix](doc/eleventy-inventory.md). Run `npm run eleventy:audit` to check the fleet, `npm run eleventy:sync` to preview updates or `npm run eleventy:packages` to test both packages against npm.

See the [MyST fleet inventory](doc/myst-inventory.md) and [drift audit guide](doc/myst-drift.md) for template comparisons and migration previews. Run `scripts/quire myst status` from Bindery and [preview fleet updates](doc/myst-drift.md#synchronize-local-checkouts) with `scripts/quire myst diff`.
For coordinated package releases, [preview and stage upgrades](doc/myst-drift.md#coordinated-package-upgrades) with `scripts/quire myst upgrade --dry-run` and check progress with `scripts/quire myst rollout-status`. `scripts/quire myst audit` summarizes drift, upgrades and open migrations for the whole fleet.
Start with the [MyST publishing handbook](doc/myst-handbook.md) for authoring, generation, testing, publication and fleet maintenance. Run `scripts/quire myst help` for the local commands.

| Path | Purpose |
|---|---|
| [`.github/workflows/ci.yml`](.github/workflows/ci.yml) | Reusable CI workflow (auto-detects Node/Python, runs a caller-supplied build command) |
| [`.github/workflows/deploy.yml`](.github/workflows/deploy.yml) | Reusable GitHub Pages deploy workflow (caller supplies `output-dir`) |
| [`.github/workflows/shared-compliance-check.yml`](.github/workflows/shared-compliance-check.yml) | Weekly + on-demand audit of every active repo against `CONVENTIONS.md` |
| [`.github/workflows/fleet-health.yml`](.github/workflows/fleet-health.yml) | Weekly builds and [MyST browser regression checks](doc/myst-drift.md#browser-regression-checks) for the books and template |
| [`.github/workflows/bindery-selfcheck.yml`](.github/workflows/bindery-selfcheck.yml) | Validates bindery's own invariants: catalog schema, shell syntax, plugin manifest, Pages freshness |
| [`.github/workflows/pages.yml`](.github/workflows/pages.yml) | Deploys `docs/index.html` to `quadriviumpress.github.io/bindery` |
| [`scripts/`](scripts/) | Catalog query/clone/compliance/pages-generation tooling -- see below |
| [`doc/codex-proofread.md`](doc/codex-proofread.md) | Fleet-wide Codex spelling/typo pass (`scripts/codex-proofread.sh`) |
| [`packages/eleventy-tools/`](packages/eleventy-tools/) | Shared Eleventy CLI, build, search, PDF and site checks |
| [`packages/eleventy-reader/`](packages/eleventy-reader/) | Shared Eleventy reader, styles and navigation |
| [`packages/myst-tools/`](packages/myst-tools/) | Shared npm package and [capability requirements](doc/myst-drift.md#composing-a-book-profile) for MyST books |
| [`config/`](config/) | Canonical Dependabot and Claude-settings templates |
| [`structure/repos.json`](structure/repos.json) | Machine-readable catalog of org repositories |
| [`structure/repos.schema.json`](structure/repos.schema.json) | JSON Schema for the catalog (`schemaVersion` 1.1.0) |
| [`CONVENTIONS.md`](CONVENTIONS.md) | Shared repo structure every book follows |
| [`skills/`](skills/) | QuadriviumPress authoring reference docs for AI assistants |
| [`.claude-plugin/`](.claude-plugin/) | Marketplace + plugin manifests packaging `skills/` as the `quadrivium@quadriviumpress` Claude Code plugin |
| [`docs/`](docs/) | Generated book index ([quadriviumpress.github.io/bindery](https://quadriviumpress.github.io/bindery/)) |
| [`doc/add-book.md`](doc/add-book.md) | Checklist for adding a book to the catalog |
| [`doc/quire-git.md`](doc/quire-git.md) | Cheat sheet: everyday git across local checkouts (`pull`/`push`/`status` all) |

## Claude Code plugin

This repo doubles as a Claude Code [marketplace](.claude-plugin/marketplace.json). It
publishes one plugin, **`quadrivium`**, bundling the [`skills/`](skills/) reference docs
(repo structure by format, MyST directive usage, attribution/licensing conventions) so any
book repo can load them as a unit.

Member repos enable it from `.claude/settings.json` (canonical keys in
[`config/claude-settings.json`](config/claude-settings.json)):

```json
{
  "extraKnownMarketplaces": {
    "quadriviumpress": { "source": { "source": "github", "repo": "QuadriviumPress/bindery" } }
  },
  "enabledPlugins": { "quadrivium@quadriviumpress": true }
}
```

Or interactively: `claude plugin marketplace add QuadriviumPress/bindery` then
`claude plugin install quadrivium@quadriviumpress`.

## Shared CI

A book's `.github/workflows/ci.yml` calls the reusable workflow, telling it how to build:

```yaml
jobs:
  ci:
    uses: QuadriviumPress/bindery/.github/workflows/ci.yml@main
    with:
      build-command: npm run build        # myst build --html / eleventy
      install-hunspell: true               # if the build spell-checks prose
```

And, for any book that deploys:

```yaml
on:
  push: { branches: [main] }
  workflow_dispatch:

jobs:
  deploy:
    uses: QuadriviumPress/bindery/.github/workflows/deploy.yml@main
    with:
      build-command: npm run build
      output-dir: _build/html             # MyST; Eleventy uses _site
    permissions:
      contents: read
      pages: write
      id-token: write
```

`output-dir` isn't defaulted because it genuinely differs by format -- check the book's own
entry in `structure/repos.json` (`build.outputDir`) rather than guessing.

## Compliance check

[`shared-compliance-check.yml`](.github/workflows/shared-compliance-check.yml) runs weekly
and on manual dispatch: it reads `structure/repos.json`, clones each active repo, and runs
[`scripts/check-repo-compliance.sh`](scripts/check-repo-compliance.sh). It **fails** a repo
missing a README title or a documented content license, and **warns** (without failing) on
migration gaps -- not yet calling bindery's reusable `ci.yml`/`deploy.yml`, or a
missing Node/npm pin -- since a repo with its own working CI still ships fine.
Active MyST books and the template also run the [MyST drift check](doc/myst-drift.md#continuous-enforcement)
in pull request CI, before deployment and in weekly compliance. Bindery self-check also runs the proposed contract against the published branches. It checks the versioned contract,
managed files, missing alternative text and solution links. Run both checks
locally from Bindery with the book and template alongside it.

```bash
scripts/check-repo-compliance.sh ../modernPhysics
python3 scripts/myst_drift.py --book modernPhysics --ci
```

## Repository catalog

The catalog uses schema version **1.1.0**. The `open-license-adaptation`
lineage replaces the former `public-domain-adaptation` name; adapted works
retain their specific licenses and are not assumed to be public domain.

The public homepage and GitHub profile also derive their book lists from this
catalog. From a fleet checkout, run:

```bash
python3 bindery/scripts/generate-discovery.py
python3 bindery/scripts/generate-discovery.py --check
```

Commit the generated changes separately in `QuadriviumPress.github.io` and
`.github`. The generator preserves the surrounding page design and includes
all active books with a live URL, grouped by subject. The weekly **Public
catalog freshness** workflow reports drift between those repositories and
the catalog. Book source links always point to the matching edition's repo.

[`structure/repos.json`](structure/repos.json) lists all QuadriviumPress repositories with
metadata: `displayName`, `type` (book/bundle/tool/config/site), `lineage` (original /
openstax-remix / open-license-adaptation), `source` (author/title/url/license for adapted
works), `format` (myst/eleventy), `deployedUrl`, `subjectTopics`, `build` recipe, and
`status`. Schema: [`structure/repos.schema.json`](structure/repos.schema.json), validated by
[`scripts/check-repos-catalog.sh`](scripts/check-repos-catalog.sh). Query it:

```bash
scripts/check-repos-catalog.sh
scripts/list-repos.sh --summary
scripts/list-repos.sh --book --format myst --names
scripts/list-repos.sh --json
```

**Adding a book**: see [`doc/add-book.md`](doc/add-book.md).

Scripts assume `bindery` lives beside member repos in a shared workspace; set
`QUADRIVIUM_WORKSPACE` or pass `--catalog /path/to/repos.json` if your checkout differs.

## Fleet operations

- **Clone the fleet** -- [`scripts/clone-fleet.sh`](scripts/clone-fleet.sh) clones every
  catalog repo as a sibling directory (`--update` fast-forwards ones already present;
  `--book`/`--type`/`--lineage`/`--only`/`--skip` filter which; `--dry-run` previews).
- **Everyday git fan-out** -- [`scripts/quire`](scripts/quire) runs any git command across
  every local catalog checkout (`quire push`, `quire pull --ff-only`, `quire status -s`).
  Cheat sheet: [`doc/quire-git.md`](doc/quire-git.md). Symlink onto `PATH` with
  `ln -sfn ~/QuadriviumPress/bindery/scripts/quire ~/.local/bin/quire` (coexists with
  OpenLyceum/Baton's `fleet`).
- **Compliance audit** -- weekly via `shared-compliance-check.yml` (above).
- **Build health** -- [`fleet-health.yml`](.github/workflows/fleet-health.yml) runs weekly,
  fanning out one job per active book using its catalog `build` recipe. The job checks out
  submodules, installs the TeX figure tools that `scripts/convert-figures.js` requires
  (dvisvgm, and pdflatex for TikZ books), runs `update:vendor` when a book defines it, and
  installs `requirements.txt` (including a `python3` kernel) so the recipe matches each
  book's own deploy. Read-only; surfaces books broken by an upstream dependency bump
  before the live site goes stale.
- **Book index** -- `scripts/generate-pages-index.sh` regenerates `docs/index.html` from the
  catalog; `bindery-selfcheck.yml` fails CI if it's out of date with a committed change to
  `structure/repos.json`.

## Node version

The fleet's Node floor is **`26`**, the same major OpenLyceum uses. It is the default
in `ci.yml`, `deploy.yml`, and `fleet-health.yml`. Node-based member repos declare
`engines.node: ">=26"`, `engines.npm: ">=11 <12"`, and `packageManager: "npm@11.20.0"`
(the npm release that ships with current Node 26). A workflow that calls
`actions/setup-node` directly, and any `.nvmrc` or `.node-version`, uses that same major.
