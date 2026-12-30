# Keeping MyST textbooks consistent

Proposed 27 December 2026. Updated 29 December 2026.

| Section | Status |
|---|---|
| 1. Navigation | Done in contract 2.2 for all 21 books and the starter |
| 2. Safe shared updates | Done. The 2.2 transition is closed and [tools releases](../myst-drift.md#releasing-a-package-update) no longer block older books |
| 3. Repeated build instructions | Done. The `rendered` capability generates the shared commands |
| 4. Visual drift | Checks written and piloted locally. No reference is approved yet, so [approve one per book](../myst-drift.md#reviewing-visual-changes) |
| 5. Learning activities | Starter examples and naming rules done. [Pilot reviewed](#learning-activity-pilot), no book changes needed |

The text below is the original proposal. Keep the [existing audit](../myst-drift.md), template,
shared package and book profiles as the sources of truth.

The local v2.1.0 audit passed for 21 books (705 TOC pages) and the four-page
template, with no blocking or review findings. The observations below come
from local source files and workflow definitions. They do not establish how
the deployed sites look or whether a particular link is broken.

## 1. Give readers predictable navigation

**First pilot, medium effort.** All 21 books offer Book catalogue and
Sources & Attribution. Eighteen send readers to GitHub for attribution and
three point inside the book. Nineteen configure the logo URL as `/`,
General Chemistry uses `/generalChemistry/` and Optics omits the setting.
Check the actual destinations under a Pages prefix before editing YAML.

- Make the logo return to the current book's start page. Keep Book catalogue
  first and Sources & Attribution second. Place optional Image credits and
  Contribute links after them. Keep edition and publisher links where needed.
- Prefer an in-book attribution page built from the existing `SOURCES.md`.
  Reuse the same text, preserve credits and resolve relative links. Keep
  existing slugs and search exclusions. Allow an explicit repository link
  where rendering the source would break credits or links.
- Pilot General Chemistry (existing local page), Optics (extra navigation)
  and Modern Physics (repository link and exports). Add source checks to
  [myst_drift.py](../../scripts/myst_drift.py) and destination tests to the
  [browser runner](../../scripts/test-myst-layout.cjs). Check the catalogue
  URL without making CI depend on an external site.

**Accept when** a reader starting deep in each pilot can reach book home,
catalogue and credits by keyboard at 320 and 1280 pixels. Verify the final
book prefix, page heading and usable back navigation. Confirm that adding a
credits page leaves chapter numbers, search results and print TOCs intact.
Then apply the same tests to all 21 books and the starter.

## 2. Make shared updates safe across repositories

**First infrastructure change, medium effort.** Today a known pending
migration fails CI. Book jobs consume Bindery main and the published
template. A change spread over several repositories can therefore interrupt
unrelated deployments while books catch up.

1. Add a temporary transition to the existing baseline schema. Record
   exact old and new versions, a responsible maintainer and a review date.
   Match complete compatible sets of template, files and tool versions.
   Keep unknown or mixed states blocking.
2. Test the next contract against the current fleet and the proposed
   starter in Bindery self-check. During the transition, report recognized
   old states as pending in CI and keep them visible in `quire myst diff`.
   Keep existing accessibility and content failures blocking throughout.
3. Publish support for both sets first, then the starter, then pilot books,
   then the remainder. List outstanding books in weekly compliance. Remove
   old support after all default branches pass the new contract. Flag an
   overdue transition for maintainer review without automatically breaking
   deployments on a calendar date.

**Accept when** a fixture rollout can stop halfway, deploy either supported
version, reject an unknown edit and revert one migrated book. After closing
the transition, the old version must fail again. Exercise the process with
a small shared CSS change before a toolchain upgrade.

## 3. Reduce repeated build instructions

**Small pilot.** Six profiles contain 12 command exceptions. Beginning
Statistics and both general chemistry books repeat the same rendered
verification build. Their check commands differ over PWA installation.

- Derive the rendered verification step from the existing `rendered`
  capability in one command builder shared by audit and sync. Keep the PWA
  decision explicit. Preserve the final site check and custom deploy inputs.
- First compare generated and current commands byte for byte. Remove only
  equivalent exceptions. Use the shared notebook and Typst
  backends and the standard MyST launcher.
- Test missing, duplicated and reordered steps. Run clean builds and checks
  in all three books, including the deployment command for each.

**Accept when** all three repeated build overrides disappear, generated
commands retain their behavior and a second sync preview is empty.

## 4. Catch visual drift beyond the first chapter

**Medium effort.** Weekly screenshots cover the top 820 pixels of selected
pages. A cache miss can establish a fresh reference. Local CSS below the
managed block can also override shared styles while the prefix still passes.

- Keep existing viewport coverage. Add targeted captures of a long equation
  or table, a caption and a solution or activity lower down. Select a stable
  example per applicable component from the inventory, with a profile
  override for unusual books. Compare each book to its own approved images.
- Compare computed body spacing, heading hierarchy, caption readability
  and keyboard focus against starter examples in both themes. Allow accent
  colors, notation, lab worksheets and interactive controls to vary.
- Store approved references with a versioned manifest and checksums in
  durable storage. Use the Actions cache for speed. On a miss, restore the
  approved set or report an unreviewed candidate. Require explicit approval
  to promote a candidate. Record browser version, fonts and source revision.

**Accept when** a deliberately clipped caption below the fold is detected,
a cache eviction cannot approve it and a book accent change alone does not
fail the shared typography checks. Pilot on the template, Modern Physics
Lab and Understanding Music Theory. Record added CI time before expanding.

## 5. Make recurring learning activities familiar

For the fleet-wide reader navigation changes, see the [MyST book alignment plan](myst-book-alignment-plan.md).

**Editorial pilot, staged by book.** The [inventory](../myst-inventory.md)
recognizes selected headings and directives. A missing match can reflect
terminology, page purpose or a different teaching approach.

- Add starter examples for objectives, worked examples, practice exercises,
  optional solutions and summaries. Define consistent labels, heading levels,
  visual treatment and answer disclosure for equivalent activities.
- Use one chapter from Beginning Statistics and one from Energy and Human
  Ambitions, plus one Modern Physics Lab activity. Have an editor identify
  equivalent elements first. Map existing synonyms and task prompts before
  proposing any prose changes. Exclude front matter and appendices from
  chapter comparisons.
- Report new inconsistencies by page and line. Keep editorial suggestions
  advisory. Preserve visible worked solutions, grouped answer keys, original
  numbering and stable cross-references.

**Accept when** the editor can follow each practice link to the intended
answer where provided, worked steps remain visible, and lab instructions
remain usable without adding artificial chapter sections. Review rendered
HTML and any affected exports before extending the pattern.

### Learning-activity pilot

Reviewed 29 December 2026 against the
[presentation skill](../../skills/quadrivium-myst-presentation/SKILL.md#learning-activities).

| Page | Objectives | Worked examples | Practice and answers | Summary |
|---|---|---|---|---|
| Beginning Statistics, chapter 1 | Learning Objective callout per section | Example 1 and 2 headings, steps visible | Exercises, with one Answers dropdown per section. The source answers odd numbers only | Key Takeaways |
| Energy and Human Ambitions, chapter 5 | None in the source | `{prf:example}`, steps visible | Numbered Problems, no answers in the source | Upshot |
| Modern Physics Lab, experiment 3 | Objectives heading | None, as expected for a lab | Pre-lab and post-lab exercises. Answers are in the instructor notes | None needed |

Every difference comes from the source or from the kind of page, so none of the
three needs a prose change. The audit now also recognizes Upshot, pre-lab and
post-lab. It still reports inconsistencies as advice only.

## Keeping the gains

Since 28 December 2026 Bindery [enforces these rules for exceptions](../myst-drift.md#zero-exceptions). Baseline 2.7 retired exceptions entirely.

Use the [existing weekly workflows](../myst-drift.md#continuous-enforcement)
to summarize new deviations, pending migrations by age, command exceptions
by reason and missing visual approvals. Separate newly observed changes
from accepted differences. Each exception should identify its purpose and
the condition for removing it. Revisit exceptions at each contract release.

For every wave, update the starter and [new-book guide](../add-book.md),
test a fresh book, preview changes with `scripts/quire myst diff` and run
`python3 -m unittest discover -s scripts/tests` and
`python3 scripts/myst_drift.py --ci` from Bindery. Build changed books
separately. Keep each migration independently reversible. Pause expansion
on a regression, revert the affected book while compatibility remains open,
and add a regression test before resuming.

## Baseline 2.7 verification

Local verification on 29 December 2026 covered the template and all 21 active
MyST books. See the [infrastructure inventory](../myst-infrastructure.md).

| Check | Result |
|---|---|
| `scripts/quire myst audit` on clean clones | 22 of 22 conform |
| Outstanding package updates | 0 |
| Registered exceptions and open migrations | 0 |
| Repeated script paths | 27, all classified in `config/myst/adapters.json` |
| Clean `npm ci` and `npm run check` with `BASE_URL` | 22 of 22 passed |
| Shared verifier and PWA installer (`scripts/test_myst_tools.py`) | 22 of 22 passed |
| Browser layout, navigation, search and offline checks | 22 of 22 passed |
| Media styles, playback and OpenLyceum theme sync | 4 of 4 passed |
| Figure reproducibility | 4 of 4 passed |
| PDF and DOCX export builds | 6 of 6 passed |

These results precede publication. Book CI and deployment read Bindery's
`main` branch and compare against the template's `main` branch, and baseline
2.7 has no transition open. Publish Bindery, the template and the books close
together. A book deployed in between will fail its drift check until all are
published. Confirm each deployment and live site afterwards with the `verify`
stage of the [rollout workflow](../../.github/workflows/myst-rollout.yml).
