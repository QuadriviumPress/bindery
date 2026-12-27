# Comparing MyST books

[The inventory](myst-inventory.md) covers the template and every active MyST
book in the [catalog](../structure/repos.json). The report reflects local
files, including uncommitted edits. It does not fetch Git history, execute
book scripts or measure deployment health.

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
```

## Continuous enforcement

The [reusable CI workflow](../.github/workflows/ci.yml) runs a separate
read-only **MyST drift** job on book pull requests and manual CI runs.
[Weekly compliance](../.github/workflows/shared-compliance-check.yml) runs
the same [action](../.github/actions/myst-drift/action.yml) every Monday at
06:00 UTC and on demand. It checks the default branches even when a book
has had no pull requests. Both workflows use catalog names for the checkouts.
Only the active MyST books and the template enter the MyST audit.

Run `python3 scripts/myst_drift.py --ci` locally for the same checks across
the fleet. Add `--book NAME` to check one book and its reference template.
Each job summary gives the contract version, page count and separate lists
of failures and review items. The summary limits each list to 40 entries per
repository. Use `--json` for full details.

| Condition | CI result |
|---|---|
| Contract error, missing TOC target or pending managed migration | Fail |
| Missing image description detected by the audit or unclosed figure | Fail |
| Explicit solution without a matching exercise label | Fail |
| Weak or truncated description, visible solution, other review item | Request review without failing |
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
- **Review** marks other differences in shared files. Compare
  stylesheet choices, cache behavior and local notes before changing them.
  A book using theme defaults may have no custom stylesheet.
- **Recognized variations** include exact exceptions and fixed service worker
  cache slugs. A different theme color is accepted only when the rendered
  template script matches byte for byte.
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
template. The `workflows` section of a profile supplies only the inputs that
differ. A null pre-build command removes the default when the build itself
runs verification. Preserve the template's single job and final flat `with`
mapping. The `pip` flag adds the updates from [the pip configuration](../config/dependabot-pip.yml).
The audit compares full files, including comments and whitespace. It also
checks both local Node version files, the reusable workflow defaults, and
shared dependencies in the manifest and lockfile.

## Apply a migration

The tool can update the Pages workflow, shared verifier, PWA installer,
service worker, offline page and shared stylesheet section. It previews the whole fleet by default
with `--dry-run`. Writes apply to one named book at a time.

```bash
python3 scripts/myst_drift.py --book musicTheory --dry-run
python3 scripts/myst_drift.py --book musicTheory --write
git -C ../musicTheory diff -- .github/workflows/deploy.yml scripts/ pwa/
python3 scripts/myst_drift.py --book musicTheory --check
```

Every target must be tracked, clean and match a reviewed previous digest.
The tool checks every target and rendered replacement before writing.
A second preview should be empty. Custom callers, book-specific verifiers,
package files, Optics PWA files, local CSS and manuscripts stay local.

## Shared verifier and offline tools

The starter holds the canonical `scripts/verify-myst.mjs`, `scripts/setup-pwa.mjs`,
`pwa/service-worker.js` and `pwa/offline.html`. Books commit standalone
copies. Run `npm run verify` in any book without a Bindery checkout.
A local JavaScript verifier can import `root` and `pages` from the common
module. Other books run it before their existing verification commands.

The renderer applies theme colors to the installer and offline page,
enables H5P cleanup only for H5P books and keeps each installed cache's
slug and version. The worker revalidates online and retains successful
responses for offline reading. Optics keeps its own installer, worker,
offline page and YAML library. Its profile records exact file digests.

Before changing a starter file, save the fleet JSON report. Review the
old `files[path].sha256` values for that file and add approved ones to
its `previous` array. Update the template fingerprint, preview the diffs,
then apply each migration. With the books' npm dependencies installed, run
`python3 scripts/test_myst_tools.py` from Bindery. This exercises nested TOC
validation and runs the standard installers twice in temporary builds.
Also run the books' own verification suites for specialized features.

## Reading styles and layout checks

MyST ships one stylesheet per site. Each book starts its configured stylesheet
with [reading.css](../config/myst/reading.css), including the end marker.
Place local rules below the marker. Set `--book-accent` on `:root` to choose a
book color. The default path is `css/custom.css`. A profile can set
`stylesheet` to the existing plugin or book stylesheet instead.

To update the common rules, move the old shared digest to `previous` in the
`css/custom.css` baseline entry. Edit the canonical CSS, record its new SHA-256
digest, update the template prefix and increment the contract version.
Preview and apply the changes with the migration commands above. Bindery
preserves everything after the end marker byte for byte. An unknown prefix,
missing marker or disconnected stylesheet fails the audit.

Run the optional layout smoke test after building the template and all books
with MyST HTML. Use Chromium and the same KaTeX release as the book
theme. Different KaTeX CSS versions can break layout of the generated SVGs.
Install test dependencies outside the book repositories.

```bash
tools=$(mktemp -d)
npm install --prefix "$tools" playwright katex@0.15.2
"$tools/node_modules/.bin/playwright" install chromium
NODE_PATH="$tools/node_modules" node scripts/test-myst-layout.cjs
```

The test loads static chapter HTML and local styles from disk in Chromium.
It checks a sample page per book and the template chapters at 320, 390,
768 and 1280 pixels in both themes, and opens the template solution.
It excludes JavaScript hydration and remote embeds. Check live interactions
and print exports separately when changing their styles.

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
A profile can specify a theme color and narrow exceptions with an exact
expected command or PWA script digest and a reason. The value `absent` covers
an alternative installer. Compare detected capabilities with the actual
book before registering a profile. Keep the rationale in the book's
`AGENTS.md` as well. Bindery's unit tests validate the
[schema](../config/myst/contract.schema.json) and catalog coverage without
requiring any sibling checkouts.
