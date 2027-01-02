# Comparing MyST books

[The inventory](myst-inventory.md) covers the template and every active MyST
book in the [catalog](../structure/repos.json). The report reflects local
files, including uncommitted edits. It does not fetch Git history, execute
book scripts or measure deployment health.

In Git checkouts the audit also checks the index against the [shared ignore rules](../config/myst/gitignore).
Tracked cache files, bytecode, temporary files and build output block CI.
Local exclusions and untracked files do not affect this check. After verifying
that a file is disposable or reproducible, use `git rm --cached -- PATH` to
keep the local copy while removing it from the index.

For archival checks, source packages and the file inventory, see
[Preserving MyST editions](myst-preservation.md).

## Run from Bindery

Use Python 3.12 with PyYAML and jsonschema. The workflow tests also use Bash and jq. The template and selected books
must be siblings of Bindery. Pass `--root /path/to/workspace` for another
collection of checkouts. The running Bindery supplies the catalog and rules.

```bash
python3 -m venv .venv-myst
. .venv-myst/bin/activate
python3 -m pip install PyYAML jsonschema
python3 scripts/myst_drift.py
python3 scripts/myst_drift.py --book modernPhysics --json
python3 scripts/myst_drift.py --book modernPhysics --ci
python3 scripts/myst_drift.py --book opiniatedMystmdBookTemplate --check
python3 scripts/myst_drift.py --dry-run
python3 -m unittest discover -s scripts/tests
```

The template is always checked first. To refresh the snapshot after a
successful inventory, use the following commands.

```bash
python3 scripts/myst_drift.py > doc/myst-inventory.tmp &&
  mv doc/myst-inventory.tmp doc/myst-inventory.md
python3 scripts/myst_inventory.py > doc/myst-infrastructure.tmp &&
  mv doc/myst-infrastructure.tmp doc/myst-infrastructure.md
```

## Find chapters to review

Run the shared inventory before adding a study aid. For example, these
commands list pages where the audit found no objectives or practice.

```bash
python3 scripts/audit-myst-fleet.py --missing objectives
python3 scripts/audit-myst-fleet.py --book opticsTextbook --missing exercises
```

Choose `objectives`, `examples`, `exercises`, `solutions` or `summaries`.
The list covers existing Markdown and MyST files in `chapters/`, `content/`
and `experiments/` from the book configuration. Review each candidate
before editing. A checklist can state objectives at the end of a chapter,
and solutions may belong to worked examples or a separate appendix.

Follow the [presentation guide](../skills/quadrivium-myst-presentation/SKILL.md)
for new material. For a short self-check in a numbered book, see
[Principles of Mechanics](https://github.com/QuadriviumPress/principlesOfMechanics/blob/main/chapters/ch-01-units-and-vectors.md).
Link to the exercise from the opening navigation and put its dropdown
solution immediately after it. Preserve source numbering and credit the
additions in the book’s sources page.

## Check the starting page

The inventory counts individual Quick review questions separately from
chapter practice. The [presentation guide](../skills/quadrivium-myst-presentation/SKILL.md)
shows the dropdown markup. Bindery sync maintains the marked block from
[review.css](../packages/myst-media/styles/review.css) in each participating
book, including books without media plugins.

After building a book, run the keyboard and narrow-screen check in Bindery.
It uses Chromium at 360 pixels wide, opens and closes all three questions,
and requests their local lesson links. Omit `--book` to check all active
books with local HTML builds. Use `--pages` for builds with a repository prefix.

```bash
npm run myst:browser -- --reviews --book opticsTextbook
```

## Shared infrastructure and duplication

Run `npm ci` in Bindery to install the pinned Acorn parser. Then run
`scripts/quire myst duplication` to compare scripts, workflow steps and
dependency versions across the catalog. The weekly compliance job runs the
same survey. It reads tracked and unignored files under `scripts/`
and `.github/workflows/` and root package and requirements files. It never
executes book code. Scripts of at least twelve lines are compared after
replacing repository names and slugs. [adapters.json](../config/myst/adapters.json)
records the book-specific purpose and the books of each reviewed same-path
variant. Any other finding, including a known path in an additional book,
is reported for review. Add an entry only after confirming that a shared
module would not serve those books.

The full survey also compares functions spanning at least nine source lines
across books, including methods and nested functions in reviewed adapters.
It parses Python with `ast` and JavaScript (`.js`, `.mjs`, `.cjs`) with Acorn.
It skips exact copies of managed files. Matching ignores source positions,
formatting, comments, Python docstrings and the function’s own declared name.
Parameters, local names and literal values still matter. Use the full survey
without `--book` for cross-book comparisons.

The survey marks new groups with `Review NEW` and exits successfully when
duplicates are the only finding. The fleet audit fails on new groups or
additional copies. Both commands fail on parsing errors.
[duplicate-functions.json](../config/myst/duplicate-functions.json) records
six reviewed groups in the PDF and LibreTexts adapters. Each entry binds a
structural digest to the exact books, paths, function names and copy counts.
Moving a function within its file leaves the entry valid. When consolidating
a group, remove its stale entry as flagged by the audit. Review new matches
for extraction into a shared module before considering a baseline change.

The 2.6 migration started with five repeated groups covering toolchain checks,
H5P preparation and review text, export metadata and download retrieval.
The shared packages now own all five. Their tests live with the packages.
The books still supply their own chapters, templates, metadata, image paths,
and any specialized checks.

### Editing shared blocks

Edit [the standard instructions](../config/myst/agents.md),
[ignore patterns](../config/myst/gitignore) or a
[renderer profile](../config/myst/figures/) in Bindery. Keep local rules and
prose outside the marked blocks. Review `scripts/quire myst diff` and run
`scripts/quire myst sync` on clean checkouts. The audit rejects missing or
duplicate delimiters. A change within a marked block shows as a migration.

The `figures` capability requires a reproducibility adapter, a renderer
profile, Python version and the [shared job](../.github/workflows/figures.yml).
The book supplies generator paths and optional `figureExtras` for SciPy and Brotli.
`audio` and `notation` jobs may run beside the shared job for books with those
capabilities, and a `visuals` job for books with a `check:visuals` script.
All four books use Python 3.14, Matplotlib 3.11.2 and the same source-pinned
Pillow with JPEG and zlib headers. Keep the source hash until a replacement
includes the ImageMath fix and reproduces the artwork. Edit the
[pins](../config/myst/figures/dependencies.json) centrally. To upgrade, add a new
profile and move one book at a time, comparing generated SVGs and reviewing
geometry before each switch. The shared job sets `NPY_DISABLE_CPU_FEATURES`
so runners with different CPUs draw identical figures. Dependabot skips
the Matplotlib profile pins in these books, including security updates, so watch for
advisories and upgrade the profile in Bindery. Run `npm ci`, install
`requirements-figures.txt` and run `scripts/check-figures.sh`. This uses a
temporary directory and ignores trailing whitespace. Modern Physics Lab
records paired SHA-256 digests in `scripts/figures/reviewed.json` for 23
diagrams with existing editorial differences. Changes on either side fail.
Retire each entry once its generator matches the reviewed SVG.

The [export smoke job](../.github/workflows/export-smoke.yml) builds the
book's PDF and DOCX fixture, its representative chapter and changed offprints.
Set `smokeChapter` in the profile and mirror it in the caller. Modern Classical
Mechanics runs notebooks and keeps its single-edition build. All four export
callers use the same Pandoc converter and artifact retrieval code.

### Testing an unpublished release

Run `scripts/prime-myst-cache.sh` in Bindery to put the exact local npm packs
in the cache. Run `npm ci --prefer-offline` in the staged books. The npm
lockfile digest must match the package. Keep publishing in dependency order.
Merge Bindery first and check both npm integrity values against the staged
locks before releasing the starter and books.

When a release also changes managed files or adapters in the books, use a
[coordinated release](#coordinated-releases). The
rollout workflow and Dependabot open version-only pull requests, so skip the
workflow for such a release and close any such Dependabot pull requests.

## Continuous enforcement

Standard CI and deployment commands run `npm run verify` once as part of
the book build. Drift checks enforce the scripts. Custom build commands
still run the shared verifier directly when installed.

The [reusable CI workflow](../.github/workflows/ci.yml) runs a separate
read-only **MyST drift** job on book pull requests and manual CI runs.
The [deployment workflow](../.github/workflows/deploy.yml) requires that job
before building a Pages artifact. Both builds run the shared Node verifier
directly after installing dependencies. The audit fails a book whose `verify`
does not start with `myst-tools verify && myst-tools structure`.
[Bindery self-check](../.github/workflows/bindery-selfcheck.yml) tests the
proposed contract against the template and each active MyST book from their
default branches. Those integration jobs only inspect book sources.
[Weekly compliance](../.github/workflows/shared-compliance-check.yml) runs
the same [action](../.github/actions/myst-drift/action.yml) every Monday at
06:00 UTC and on demand. It checks the default branches even when a book
has had no pull requests. Its fleet audit, `scripts/quire myst audit`, also
reports outstanding upgrades, fails on expired or completed migrations and
lists unclassified duplication. A later step reports npm advisories.
Only the active MyST books and the template enter the MyST audit.

Run `python3 scripts/myst_drift.py --ci` locally for the same checks across
the fleet. Add `--book NAME` to check one book and its reference template.
Each job summary gives the contract version, page count and separate lists
of failures and review items. The summary limits each list to 40 entries per
repository. Use `--json` for full details.

| Condition | CI result |
|---|---|
| Contract error, missing TOC target or pending file migration | Fail |
| Shared package or pinned dependency at another version outside an open migration | Fail |
| Edited managed block, file or asset | Fail |
| Local alias of a managed command, local copy of a shared module or repeated renderer pin | Fail |
| Custom `pre` or `post` hook on a managed command or `test` | Fail |
| Workflow or job that the profile does not declare | Fail |
| Relaxed `structure` flag, `verify` step that can hide a failure, or undeclared `error_rules` entry | Fail |
| New infrastructure exception or redundant profile setting | Fail the contract |
| Compatibility allowance without an open migration | Fail the contract |
| Missing `AGENTS.md` heading | Fail |
| Missing image description detected by the audit or unclosed figure | Fail |
| Explicit solution without a matching exercise label | Fail |
| New cross-book function duplication or a function scan error | Fail the fleet audit |
| Weak or truncated description, visible solution, other unclassified duplication | Request review without failing |
| Different chapter structure, unpaired exercise or grouped appendix answers | No required change |

The inventory command `--check` retains its infrastructure scope. The
additional editorial checks run in `--ci`. The audit never applies migrations.
Review the reported file and line, fix the source or preview a managed
migration, and rerun the check. A missing reference template affects every
book. Check the template first when several jobs report the same failure.

Book CI uses Bindery’s main branch and the published template. Template CI
checks the proposed template itself. Coordinate changes to contract hashes,
template and book profiles so the versions agree when published. Run the
full local comparison before rollout. Making a failed check prevent merging
requires the repository’s branch rules to require that check.

## Interpret the report

- **Errors** include missing checkouts, changed template fingerprints,
  unexpected command or PWA changes, mismatched pins and lockfiles, missing
  metadata, missing TOC targets, infrastructure drift and capability mismatches. These fail the audit.
- **Migrations** match a known previous implementation. They also fail
  `--check`. Use `--dry-run` to see unified diffs.
- **Review** lists work covered by an open migration.
- **Recognized variations** are workflows rendered from a book profile.
  A different theme color is accepted only when the rendered
  template file matches byte for byte.
- **Editorial findings** come from the existing source inventory. JSON includes
  page paths, line numbers, directive counts and unlisted files. The report
  also quotes each book's own presentation notes. Inspect rendered pages to
  assess accessibility and pedagogy.

## Editorial review

The coverage table counts each TOC page once per element, including front
matter and appendices. It recognizes selected English headings, bold labels
and MyST directives. Check a book’s own terminology before treating a blank
cell as a gap. A lab may use a task sheet and a notebook may use prompts.

Use `python3 scripts/audit-myst-fleet.py --book thermodynamics --json` for
page-level evidence. The `solution_review` list identifies explicit solution
directives without a matching exercise label in the book or without the
dropdown class. It cannot judge whether an answer is correct. Keep grouped
answer keys in their original order and preserve visible worked examples.
Do not infer an answer from an adjacent numbered item.

For a conversion, compare the original and revised labels and numbers, then
check the generated HTML. Confirm that images render with the intended alt
text, that answers retain their visibility and that links reach the correct
problem. Use the book’s `scripts/figure-alt.json` where present to preserve
reviewed descriptions across source imports. The source audit flags selected
generic or truncated descriptions. It cannot detect every misleading caption
or a directive that renders as literal text.

## Infrastructure profiles

The audit renders the expected CI, deployment and Dependabot files from the
template. Bindery derives kernel setup from execution, dictionary setup from
`spelling`, and print setup and timeout from `printBackend`. The optional
`memory` value selects a 6 or 8 GiB Node heap. Python updates follow figures,
execution or `pythonSources`. Notebook exports bundle Word with the single
PDF. Other export jobs provide a separate Word artifact and student PDF.
The audit compares full files, including comments and whitespace. It also
checks both local Node version files, the reusable workflow defaults, and
shared dependencies in the manifest and lockfile.

## Synchronize local checkouts

Version 1.5 added deployment checks, site configuration validation and fleet
integration tests. Version 1.6 adds the following commands from Bindery.

```bash
scripts/quire myst status
scripts/quire myst diff
scripts/quire myst sync --dry-run
scripts/quire myst sync
scripts/quire myst verify
```

Use `--root PATH` for another directory of sibling checkouts. Add
`--book musicTheory` to limit changes to one book. Its template is still
audited. The template itself can receive dependency upgrades by name.

- `status` lists infrastructure findings and exits nonzero for errors or pending migrations.
- `diff` and `sync --dry-run` show the same proposed patch without writing to checkouts.
- `sync` checks the entire selection before writing. A missing checkout,
  unknown infrastructure change or inconsistent lock stops the batch.
  Each target must be tracked, clean and unlinked. Changes elsewhere stay
  local. The command reruns the source audit and leaves edits for review.
  It never commits, pushes or installs into a book.
- `verify` runs the same source and editorial audit as CI. Run
  `npm ci` and `npm run check` in affected books to test builds separately.

For a dependency rollout, open a [migration](#bounded-migrations), update
`pins` in the baseline and record reviewed
old versions under `previousPins` by package. The manifest, lock root and
installed-version record must agree on the previous version. Optional
dependencies upgrade only where declared. For a Node/npm change, record
the complete previous `packageManager` and `engines` pair as an object in
`previousToolchains`. Update both reusable workflow defaults as well.
Both Node version files must agree with the old major. Previews and writes
regenerate affected locks with npm in temporary directories with lifecycle
scripts disabled. Use the target npm version and allow registry access or
provide a populated npm cache. Review transitive dependency changes.

For CI, deployment, Dependabot and the offline files, register
the exact old digest in the file's `previous` list. Include each reviewed
profile variant. Replacements use the current template and book profile.
Local CSS after the shared marker and manuscripts stay
local. A second preview should be empty. The lower-level
`python3 scripts/myst_drift.py --book musicTheory --write` remains available.

## Site coverage

CI runs `npm run check`. It runs `verify`, builds strict HTML with link checks,
runs any rendered assertions, installs the PWA and checks the site. Include
`npm test` once in `verify` when a test suite exists. A test alias for
`npm run check` must stay outside `verify` to avoid recursion.

Pages runs `npm run deploy`, which runs `verify` and a strict build with the
same offline and site checks. It leaves external links to pull request CI, so
a slow or unavailable website cannot hold up publication. Books with
an `exports` profile download them in the workflow's pre-build step, the only
step with the Actions token. Export media books prepare metadata and build
with link checks. Typst books build their print editions during deployment.
The [shared worker](../packages/myst-tools/pwa/service-worker.js) derives cache names
from the registration scope and removes superseded versions within that scope.

The [site schema](../config/myst/site-check.schema.json) validates each
enabled book's `scripts/site-check.json`. Include at least one searchable page.
Keep each profile's `hiddenPages` set to false in the search map.
List each `requiredAssets` path in `required` and cover its stable URL
through `staticDirs` or `staticFiles`. The build checks the actual files
and search index. Commands cannot be overridden.

## Shared verifier and offline tools

Bindery holds the source of [`@quadriviumpress/myst-tools`](../packages/myst-tools)
and publishes it to the public npm registry. Each book pins an exact version
and its lockfile records the integrity, so `npm ci` needs no token.
Dependabot proposes new releases in each book.

The drift audit requires the exact current release and a matching lockfile
entry. Only a book listed in an open [migration](#bounded-migrations) may
keep the one earlier release that the migration names.

Books run the package through its `myst-tools` command.

| Command | Purpose |
|---|---|
| `myst-tools verify` | Check metadata, TOC files and the shared reading styles |
| `myst-tools structure` | Check the TOC, print chapter list, frontmatter, labels, references, local links, images, alt text, footnotes, fences and conversion residue. Unused images and odd dollar signs are warnings. Add `--print` for books with PDF exports or `--no-unused-images` to reject unused images. The audit rejects `--allow-unused-footnotes` |
| `myst-tools rendered` | Compare the built pages with the counts in `source/manifest.json`, then run `scripts/verify_rendered.py` if the book has one |
| `myst-tools site` | Build HTML, validate imported content with `--rendered`, install reader assets and check the site |
| `myst-tools pwa` | Install offline assets in `_build/html` |
| `myst-tools check-site` | Check published files and search visibility |
| `myst-tools photos photo.jpg` | Write AVIF copies of selected photographs |

A book verifier can import `root` and `pages` from
`@quadriviumpress/myst-tools/verify`. The offline installer reads `themeColor`
from `scripts/site-check.json` and handles H5P when `h5p/embed.html` exists.
The installer reads the worker and offline template from the pinned package, applies the book color and inserts keyboard navigation on MyST pages. Books keep their local CSS. Optics uses the
same installer and scoped worker with its blue theme and existing artwork.
See the [offline reading guide](../packages/myst-tools/README.md#offline-reading) for download behavior. Run `node --test scripts/test-myst-offline.mjs` with Chromium installed to test scoped updates, failure recovery and removal.

### Shared configuration

Each `myst.yml` starts with this line.

```yaml
extends: node_modules/@quadriviumpress/myst-tools/myst.base.yml
```

[myst.base.yml](../packages/myst-tools/myst.base.yml) sets the theme, the
first two navigation links and the rules for external links. MyST merges
mappings but replaces lists. A book that needs its own `site.nav` or
`project.error_rules` must repeat the shared entries, and the audit checks
that it does. Extra error rules must belong to a declared capability: export
downloads and print rendering for export books, and Spotify track links for
audio books. Run `npm ci` before any `myst` command, since the file comes
from the package.

### Media plugins and print exports

[`@quadriviumpress/myst-media`](../packages/myst-media) holds the simulation,
animation, video, audio, H5P and export plugins. Books that use them pin an exact
version and list the files under `project.plugins` in `myst.yml`. The other
books do not install the package. Select `audio` before `export` to install the player, print
styles and stable clip URLs. Add any new plugin to the shared package.

The [shared print driver](../packages/myst-tools/build-exports.sh) handles
two-edition TeX, single-edition XeLaTeX, executed notebooks and Typst.
The package owns image substitution, float repair and Word preparation.
Keep the export slug and book-specific conversion settings in the book's
[print adapters](../packages/myst-tools/README.md#print-backends).
Typst books package print downloads during deployment and copy configured outputs for local previews.
The other print books call the shared [exports workflow](../.github/workflows/exports.yml).

```yaml
jobs:
  exports:
    uses: QuadriviumPress/bindery/.github/workflows/exports.yml@main
    with:
      name: quantum-mechanics
```

Keep the caller named `exports.yml`, since `myst-tools fetch-exports` looks
for runs of that file. The audit requires the shared plugins and export caller declared in each profile.
It rejects local copies, missing registrations and incorrect artifact names.

### Composing a book profile

Every book inherits `standard`, including offline installation through `myst-tools site`, in [capabilities.json](../packages/myst-tools/capabilities.json).
The audit combines it with all entries in the book's `capabilities` array.
Each adds checks for dependencies, files, directories, scripts, verification
steps, command flags or reusable workflow inputs. A vertical bar lists
alternatives within a requirement, such as `build:pdf|pdf`. For example,
`["pdf", "docx", "execution"]` adds both export
commands, execution flags and kernel registration in CI and deployment. Missing requirements
fail CI even if the source inventory still detects that capability.

### Releasing a package update

1. Edit the package and bump its version. Set the same `toolsVersion` in the
   baseline. Use a new major version only when books must change by hand,
   since the audit then blocks every book on the old one.
   In the same change, open a [migration](#bounded-migrations) for the books
   still on the previous release. Without one their deployments fail.
2. If `reading.css` changed, append the SHA-256 of the previous file to
   [reading-history.json](../packages/myst-tools/reading-history.json) and
   record the new digest under `css/custom.css` in the baseline.
3. Run `scripts/release-package.sh myst-tools --check`. It tests the package and
   fails if a published version changed without a version bump.
4. Merge to `main`. The [publish workflow](../.github/workflows/publish-myst-tools.yml)
   releases the version through npm trusted publishing. Use the staged rollout below or merge equivalent
   Dependabot pull requests in the books.

The steps are the same for `myst-media`, except that it has no baseline
entry. Its version comes from its own `package.json`.

Use `scripts/quire myst sync` for managed starter files. Worker and offline template changes ship with the npm package.

Before changing a starter file, save the fleet JSON report. Review the
old `files[path].sha256` values for that file and add approved ones to
its `previous` array inside an open migration. Update the template fingerprint, preview the diffs,
then apply each migration. With the books' npm dependencies installed, run
`python3 scripts/test_myst_tools.py` from Bindery. This exercises nested TOC
validation and runs the standard installers twice in temporary builds.
Also run the books' own verification suites for specialized features.

## Reading styles and layout checks

MyST ships one stylesheet per site. Each book starts its configured stylesheet
with [reading.css](../packages/myst-tools/reading.css), including the end marker.
Place local rules below the marker. Set `--book-accent` on `:root` to choose a
book color. Use `css/custom.css` in every book.

To update the common rules, [release the package](#releasing-a-package-update).
In each book the shared verifier compares the committed block with the
installed release. It replaces a block from an earlier release, keeps
everything after the end marker, and asks you to commit the result. CI makes
the same update before building, so a Dependabot pull request deploys the new
styles while that book is in an open migration. An edited block, missing marker or disconnected stylesheet fails.

## Image descriptions and captions

The audit lists three kinds of finding for an editor to read. They never fail a
build, because only a person can judge the wording.

- `image-weak-alt` and `figure-weak-alt`: the description is a placeholder such
  as "Figure" or "Figure 14.6", ends in an ellipsis, or contains LaTeX, an HTML
  tag, a link or a web address.
- `figure-caption-fragment`: the caption starts in mid-sentence. An import
  probably took it out of the paragraph.

## Browser regression checks

The [weekly build workflow](../.github/workflows/fleet-health.yml) runs
the 1.7 Chromium checks after each MyST build, including the template.
It uses the Pages repository prefix. A check-only build that omitted PWA
installation gets the offline files before the browser starts.

For a local run, build HTML with PWA assets in the book first. From Bindery
use the following commands for a book built without a Pages prefix.

```bash
npm ci --ignore-scripts
./node_modules/.bin/playwright install chromium --only-shell
npm run myst:browser -- --book modernPhysics --output /tmp/myst-reference
npm run myst:browser -- --book modernPhysics --output /tmp/myst-current --baseline /tmp/myst-reference
```

Omit `--book` to test the entire local fleet, or pass a sibling checkout
root as the positional argument. For a single build at a custom path, add
`--book NAME --dir PATH_TO_HTML`. Add `--pages` for builds produced with
`BASE_URL=/NAME`. The runner starts a temporary loopback origin per book
so service workers can control navigations. It uses the pinned local
KaTeX styles and fonts. The CSS fixture is the unmodified dist/katex.min.css
from katex@0.15.2, the release requested by the theme. The runner checks
the installed font bytes against that release. Remote embeds are outside this test.

The runner checks the first chapter or lab (otherwise the first article)
and both template chapters in light and dark modes at 320, 390, 768 and
1280 pixels. It checks page and element overflow, scrollable equations and
tables, figure loading, captions and the reading palette. Screenshots cover
the first 820 vertical pixels with dynamic frames, videos and canvases masked.

It also photographs whole components wherever they fall on a page: a display
equation, a table, a captioned figure and an exercise, at 320 and 1280 pixels
in both themes. The sample is the longest example on the first chapter that has
one. To choose another page, set `visualSamples` in the book's profile, for
example `{"table": "ch-04-data"}`.

Shared typography rules apply to every book. They check body line spacing,
heading sizes that decrease with level, caption size, captions cut off by their
box, and a visible focus outline. Accent colors, notation and widgets may vary.
`scripts/tests/test-myst-typography.cjs` proves that each rule catches its fault
and that a color change passes.

Separate interaction checks follow a navigation link and a search result,
toggle an available solution, operate a local animation and load a published
H5P activity where present. A comment-only worker revision tests activation
without changing files. Chromium then goes offline and checks a visited
chapter and the fallback for an unvisited URL.

### Reviewing visual changes

A person approves the reference images for each book. They are stored as assets
of Bindery's `myst-visual-references` release.
[visual-references.json](../config/myst/visual-references.json) records each
file's SHA-256 hash, source commit, browser version and approval date. The
weekly run downloads the approved set and checks the hash before comparing.

A book without an approved set still runs every other check. The run warns, and
uploads the images as an unreviewed candidate. It never approves its own images.

An RGB channel difference above 32 counts as a changed pixel. More than 2%
changed pixels fails the comparison, and so does a changed component size or a
missing reference image. The `reader-BOOK` artifact holds the current image, a
`.before.png` reference and, for pixel changes, a `.diff.png` with changes in
pink. Artifacts are kept for 30 days.

A browser upgrade can shift text slightly on every page. When the approved set
came from another browser version, the run warns, skips the comparison and
uploads a new candidate.

To approve a first set or an intentional change:

```bash
scripts/visual-reference.sh approve BOOK RUN_ID
```

The command downloads the candidate from that Fleet build health run, asks you
to look at the images, uploads them and updates the manifest. Commit the
manifest to finish. Approve only images from Actions, because another operating
system draws text differently.

## Maintain the contract

[baseline.json](../config/myst/baseline.json) holds toolchain pins, command
defaults and SHA-256 fingerprints of reviewed template files. When changing a
standard, update the template and contract together, increment the baseline
version, and verify the template build. Use `sha256sum` on the reviewed files.
Only add a previous hash to a managed migration after verifying that replacing
that exact version preserves behavior. New migration types need their own
write implementation and tests.

[profiles.json](../config/myst/profiles.json) has one entry per active MyST
book. Capabilities describe detectable build commands and asset directories.
A profile can specify a theme color. Capabilities and media choices are
permanent, such as `execution` for notebooks. Custom hooks, plugins and
commands are [not accepted](#zero-exceptions). Keep the title, TOC,
license and subject-specific assets in the book.
Common configuration comes from the package through `myst.yml` extends.
Compare detected capabilities with the actual
book before registering a profile. Keep the rationale in the book's
`AGENTS.md` as well. Bindery's unit tests validate the
[schema](../config/myst/contract.schema.json) and catalog coverage without
requiring any sibling checkouts.

## Zero exceptions

Since baseline 2.7 the contract accepts no book exceptions. Profiles hold
capabilities, book data and resource tiers. Custom commands, post-build
hooks, local plugins, workflow overrides and relaxed checks fail validation.
When a book needs something new, add a shared capability or managed module
in Bindery and select it in the profile.

[The rules](../scripts/lib/myst_exceptions.py) also reject:

- settings that repeat a default or have no effect;
- `error_rules` and workflow jobs beyond those a declared capability allows;
- shell syntax in `verify`, or in scripts it calls, that can hide a failure.

Stricter `structure` flags such as `--print` and `--no-unused-images` are
allowed. `verify` accepts no other arguments to the two shared checks.

```bash
scripts/quire myst exceptions
scripts/quire myst exceptions --base origin/main
scripts/quire myst exceptions --book opticsTextbook
```

The report fails if any book relaxes verification. `--base` lists exceptions
retired since an earlier revision. When you add a profile setting or a
`structure` flag, classify it in `myst_exceptions.py`.

## Bounded migrations

No migration is open. To move books to a new package release, or through
`previousPins`, `previousToolchains` or `previous` file hashes, add one
`migration` to the baseline:

```json
"migration": {
  "target": "2.8.0",
  "owner": "QuadriviumPress maintainers",
  "deadline": "2027-03-01",
  "repositories": ["opiniatedMystmdBookTemplate", "modernPhysics"],
  "packages": {
    "@quadriviumpress/myst-tools": {"from": "2.9.0", "to": "2.10.0"}
  }
}
```

`target` equals the baseline `version`, and each `to` equals the current
release. A listed book may use any release from `from` up to `to`, so a
migration can absorb a newer release partway through. Omit `packages` when only other allowances are in use. The fleet
audit rejects deadlines more than 90 days away. After the deadline, listed
books that still lag on a package fail their drift check. The migration is
complete when every listed book uses the target releases and has no pending
changes. The fleet audit then fails until you remove the migration and its
allowances.

## Coordinated package upgrades

Run from Bindery with up-to-date sibling repositories. The preview and
upgrade commands check npm integrity before applying any changes. The
existing sync writer checks for dirty targets and rolls back failed writes.

```bash
scripts/quire myst upgrade --dry-run
scripts/quire myst upgrade --canary
scripts/quire myst upgrade --book modernPhysics
scripts/quire myst upgrade --all
scripts/quire myst rollout-status
```

Run `npm ci`, `npm run verify` and `npm run build` in the changed canaries
before expanding. The template and profiles marked `canary` cover basic,
rendered, media and notation books. Local commands leave edits uncommitted.
Status uses local manifests and locks and exits nonzero for pending upgrades.

The [rollout workflow](../.github/workflows/myst-rollout.yml) operates on
GitHub default branches. Dispatch `preview` first. For `canary` and `fleet`,
configure `MYST_ROLLOUT_TOKEN` with contents and pull request write access
to the target books. Only the PR step receives that secret. Review and merge
successful canary PRs before dispatching `fleet`. Expansion checks the
canaries' main branch package versions, deployment runs and live sites.
After merging the remaining PRs run `verify` to repeat those checks for
every book. Preview and verification never open PRs. Then close the migration.

## Coordinated releases

For book-owned files, update each book's configuration, content and lockfile together.
Run the fleet audit on the proposed checkouts before publishing Bindery.
Pending file changes and navigation errors block CI. Only the version allowances
listed under [bounded migrations](#bounded-migrations) can defer package updates.

Build with `BASE_URL=/NAME` and run `npm run myst:browser -- --pages --book NAME`
from Bindery. The tests activate home and credits with Enter, check browser
history and inspect the catalogue URL at 320 and 1280 pixels.

## OpenLyceum simulations

For books with `plugins/simulation.mjs`, the HTML installer connects OpenLyceum
iframes to the reader theme. Light mode selects the projector profile and dark
mode selects the default profile. The reader sends an
`openlyceum:setColorProfile` message when the frame loads and when the theme
changes. This preserves the running simulation and its URL. Older simulations
without the listener keep their own profile until updated.

After building Modern Physics, Optics, Physics of Music and Quantum Mechanics,
run `node scripts/test-openlyceum-theme.cjs` in Bindery. The test uses the
reader controls in Chromium and intercepts external requests to check the
messages and iframe state offline.

### Regenerating media configuration

Edit a book's media profile, then run `scripts/quire myst media --book NAME --dry-run`.
Review the diff and repeat without `--dry-run` to apply it to clean tracked files.
Use `scripts/quire myst verify --book NAME` afterwards. The generator owns the
marked MyST plugin and static file lists, marked media CSS, media dependencies
and H5P preparation scripts. Declare extra assets in `localStatic`.
Keep book CSS overrides after the managed block. Adding a first media profile
requires placing the marker pairs in the project and stylesheet first.
Removing an unused dependency or hook requires review because other book scripts
can still use it.

The regular sync command maintains shared asset copies. The H5P player comes
from the pinned npm distribution. The CLI reads the package's H5P templates
and player distribution directly. Keep the managed embed source for PWA detection.

For animation books, sync manages the runtime and its public entry point.
The palette stays in each book's local style.js. Set `docxNavigation` to
manage the optional Word navigation transform from myst-media. Run
`node scripts/test-myst-media.cjs` with Chromium installed and the media
books checked out as siblings to check screen and print visibility and
reduced-motion playback.

## Managed source modules

Bindery keeps [shared modules](../config/myst/shared/) alongside its contract.
The files in each selected book work with clean npm installs and standalone
source imports. Edit the canonical file first, review `scripts/quire myst diff`,
then run `scripts/quire myst sync`. The duplication survey omits only exact
matches already checked by the drift audit.

| Selection | Bindery owns | Book owns |
|---|---|---|
| chapterValidation | Markdown, style, reference, image, label and alt text checks, reports and reusable Node tests | Chapter mappings in `scripts/config.json`, content under `content/ChapNN…/` and edition-specific tests |
| Typst print backend | Published PDF and Word link checker and regression test | Download page and export definitions |
| figures | Matplotlib SVG output, metadata and figure cleanup | Artwork, palette, DPI, padding and metadata overrides |
| notation | VexFlow rendering, SVG labels and overlays | Definitions, font metrics, subset and print conversion |
| quizGenerator | H5P builders, metadata, images and output checking | Questions and whether to update Markdown fallback text |
| animation and h5p media | Clearing stale animation output and checking that embeds are published | Animation pages and quiz content |
| html-archive | HTML archive, chapter discovery, link rewriting, Pandoc, math symbols, list tables and AVIF copies traced to their JPEGs | Edition manifest, figure replacements, review links and credits |
| html-index | All html-archive helpers plus SVG shapes, source and asset checksums, chapter coverage and restricted bytes | Chapter counts, editorial corrections and replacement ledger formats |
| pdf-glyphs | Unicode math decoding, mixed prose and math runs, spacing and script classification hooks | Fonts, symbol mappings, script geometry and equation rendering |
| pdf-blocks | All pdf-glyphs helpers plus stacked fractions, script geometry, fragment merging, artwork, captions, tables, text cleanup and figure export | Page dimensions, columns, font rules, OCR, numbering and chapter assembly |
| libretexts | Crawl and outline generation, cached HTML conversion, math delimiters, figure numbering, section assembly and image retrieval | Book metadata, math corrections, footer filters, callouts and reference conventions |

Matplotlib generators share `scripts/figures/figure_output.py`. Run
`scripts/check-figures.sh` with the pinned renderer to compare outputs with
the committed artwork, including the reviewed lab illustrations. For the
standard-library SVG renderers, regenerate in a copy and compare the output
directories and replacement ledger. The local drawing classes choose the
precision, styling, accessible descriptions and subject-specific geometry.
PDF editions set their own crop bounds and rejection rules in
`scripts/render_figures.py`. Check both the images and the annotated document.

The LibreTexts profile installs `libretexts_html.py` as `scripts/html_to_myst.py`
to preserve both books' import paths. The crawler reads `BOOK` from each
book's `config.py`. Keep edition-specific rendering in `libretexts_rules.py`.
Introductory Chemistry uses an independent converter for its source markup.

For HTML changes, compare disposable conversions using the same outline and
HTML cache or the same pinned upstream archive. Check Markdown, image files,
source manifests and archives. Published chapters may contain manual edits.

Dynamics uses pdf-glyphs to retain its vector fallback for ambiguous equations.
Energy and Human Ambitions and Thermodynamics use pdf-blocks. Their local
`mathtext.py` supplies font classification and equation callbacks. Their
`layout.py` supplies page bounds and the body size for text fragments.
When adding a source module, copy it from Bindery into each selected book's
`scripts/` directory for the first time. Sync updates existing tracked copies.

Check conversion changes in disposable copies with the same PDFs, Python
dependencies and `PYTHONHASHSEED`. Run `python3 scripts/convert_pdf.py` for
Dynamics and `sh scripts/build.sh` for the other two. Compare the staged
Dynamics edition, both extracted JSON files, Markdown and images byte for
byte. Regeneration can overwrite manual edits in a working book.

Other project validators cover local requirements such as experiment figures,
source PDF coverage, licensing, audio directives and exercise difficulty.
Shared structure and site checks run independently of those validators.
