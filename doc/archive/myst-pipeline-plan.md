# Speeding up MyST builds and publication

The timing pilot has ended. Its historical workflow is linked below.

Proposed 28 December 2026. Scope covers the 21 active MyST books in the
[Bindery catalogue](../../structure/repos.json). Keep local author commands
working and measure PR feedback separately from Pages publication.

## Decision on 28 December 2026

Use six concurrent books per matrix for the pilot and for the regular
Bindery MyST integration audit. The pilot retains width two for comparison.
Pages still requires a successful drift check before the build starts.

Both pairs used identical book and Bindery commits and the same verified
Optics cache entry. All 56 jobs passed. Times are seconds.

| Pair | Width 2 elapsed | Width 6 elapsed | Width 2 runner | Width 6 runner |
|---|---:|---:|---:|---:|
| First | [237](https://github.com/QuadriviumPress/bindery/actions/runs/52416926929) | [124](https://github.com/QuadriviumPress/bindery/actions/runs/52416633521) | 381 | 385 |
| Repeat | [206](https://github.com/QuadriviumPress/bindery/actions/runs/52417653446) | [100](https://github.com/QuadriviumPress/bindery/actions/runs/52418146310) | 381 | 349 |

Median elapsed time fell 49.4% and median summed job time fell 3.7%.
These measurements cover the six-book pilot. The regular audit previously
allowed four concurrent books, so its speedup may differ.

## Running the pilot

The [timing report](../../scripts/myst_timings.py) reads GitHub using the authenticated
`gh` CLI. Run from Bindery. Output is JSON and durations are in seconds.

```sh
python3 scripts/myst_timings.py > timings.json
python3 scripts/myst_timings.py opticsTextbook --workflow deploy --limit 3
python3 scripts/myst_timings.py modernPhysics --workflow exports
```

By default the report requests up to ten successful CI and ten successful
deploy runs per active book, scanning at most 500 completed runs per workflow.
It counts intervening failures, other conclusions and extra attempts. Job
timings describe the latest successful attempt. Responses are cached for ten
minutes. A theme hit is inferred from successful restore and skipped save
in workflows that expose those steps. Unknown cache state stays null.
Cross-book pushes within 180 seconds of the first push are classified as
a batch. Use `--window` to change that approximation. The observed span covers
only sampled runs. Compare matching SHAs and separate cold and warm runs.

On 28 December the larger sample contained 210 successful deployments and
202 successful CI runs. Median deployment elapsed time was 155.5 seconds.
For the 195 serial three-job deployments with comparable stages, median
elapsed time was 161 seconds. Starting drift and build together at the
first job start gives a modeled median of 101 seconds, assuming unchanged
job durations and final handoff. This optimistic estimate excludes added
runner contention and cannot establish production savings.

The [manual workflow](https://github.com/QuadriviumPress/bindery/blob/828d979fea709611bd0da91c2cc832b65eec23da/.github/workflows/myst-pilot.yml) runs in Bindery.
It resolves each book's main SHA once for both audit and build. Run canaries
first, then extended after the Optics cache scripts reach its main branch.
Compare widths 2 and 6 with unchanged pins. Each matrix has its own limit.
Use the workflow summary to check SHAs and cache state. The pilot omits
external print downloads, Pages setup, upload and publication. Its measurements
cover audit and build scheduling only. A failed or skipped branch fails
the verdict. Production still requires successful drift before build.

Optics shares HTML diagnostics in memory and retains a separate link check.
Its standalone validators still run independently. One warm local comparison
took 8.0 seconds combined and 14.1 seconds separately. The final post-export
HTML build remains necessary to package current downloads. Two local cache
hits took about 33 seconds each for the deploy script. Cold compilation
encountered heavy local memory pressure, so use hosted measurements for
the speed target.

Only the extended pilot supplies `PRINT_CACHE_DIR` and `PRINT_CACHE_KEY`.
The cache covers the configured 12 PDFs and 11 chapter DOCX files. The key
includes tracked and unignored inputs outside the website and documentation
directories, print templates, fonts, tool versions, runner image and base URL.
The restore verifies the manifest and file digests before copying and runs
the normal format checks. Omit both variables for an unconditional rebuild.
Bump the workflow cache prefix to retire a bad immutable entry.

## Baseline

The table below records one successful Pages run per book from the same
28 December rollout. Median elapsed time was 173 seconds. The median Build
step took 8 seconds and its entire job took 30 seconds. Across all 21 runs,
59% of combined elapsed time fell before the first job or between jobs.
This includes scheduling, dependency handoffs and any concurrency waits.
The timestamps cannot distinguish those causes. A simultaneous rollout
can exaggerate delays compared with a single author push.

## 1. Establish repeatable measurements

Add a read-only report under Bindery scripts using the Actions runs and jobs
APIs. Start with the last ten successes per book and workflow where available.
Separate PRs, isolated pushes and rollout batches. Record SHA, run attempt,
cache hits when available, job gaps, step durations, total runner time and
time to the last published book. Track failures and retries separately.
Report median and p90 with sample sizes. Compare matched changes on the same
runner class and distinguish cold and warm builds. Use existing timestamps
before adding instrumentation inside long commands.

## 2. Remove repeated work in Optics

The [Optics build log](https://github.com/QuadriviumPress/opticsTextbook/actions/runs/52407415892/job/162111024781)
shows about 17 seconds for reference validation and 8 for image validation.
Both validators launch an HTML build. The reference check also runs a link
check. The deploy script builds HTML a third time.

1. Capture stdout, stderr and exit status once per HTML invocation and let
   both validators consume the same result. Keep standalone fallbacks and
   retain link checking. Compare reports on a clean checkout, a warm build,
   a missing image and a broken reference. Aim to save at least 5 seconds.
2. Measure the final HTML build separately. Reuse earlier HTML only if
   generated download links and packaged files remain identical after exports.
3. PDF and DOCX took roughly 54 and 74 seconds of the 145-second Build step.
   Pilot reuse of complete, verified print artifacts for site-only changes.
   Key them on all print inputs, including sources, images, templates, fonts,
   tool versions and scripts. Rebuild on a miss, uncertainty or incomplete set.
   Keep the current Typst and chapter DOCX checks. Confirm every advertised
   download, including whether the full DOCX warning reflects a real link.
   Test an image edit and a missing artifact. Target at least 90 seconds saved
   on a hit. Avoid concurrent writers to the same MyST build directory.

## 3. Reduce fleet deployment waits

First replay measured job schedules to estimate the benefit of overlapping
drift and build. The [deploy workflow](../../.github/workflows/deploy.yml) and
[tests](../../scripts/tests/test_myst_ci.py) deliberately require drift to pass
before caller commands run. Preserve that boundary by default.

- Test staggered rollout batches against the current dispatch pattern.
  Measure from first dispatch to final publication, including any delay
  introduced by batching. Reject changes that just move the wait upstream.
- If gaps remain large, trial parallel drift and an isolated read-only build
  in a nonpublishing workflow modeled on [PR CI](../../.github/workflows/ci.yml).
  Remove write and OIDC permissions from the build, check Pages configuration
  and artifact access, and keep the audit independent. Moving the gate requires
  an explicit decision to allow caller code to run before drift passes.
  Require both jobs on the same SHA before publication and test forced
  failures of each. Keep other formats on their existing path.
- Adopt only if matched rollout median elapsed time improves by at least 15%
  without worsening fleet completion time or increasing runner time over 5%.
  Keep the current serial workflow if the pilot fails.

## 4. Roll out and verify

Use a pinned pilot workflow before changing Bindery main, which callers
inherit immediately. Start with Beginning Statistics, Modern Physics and
Understanding Music Theory. Include Optics for exports, Modern Classical
Mechanics for notebook execution and General Chemistry for a large HTML build.
Run Bindery unit tests and the full drift audit. Check prefixed URLs, links,
search, offline assets, notebook results and downloads. Expand to the starter
and remaining books only after the pilot passes. Revert the workflow change
or disable artifact reuse on regressions. All thresholds above are proposed
acceptance criteria.

Keep npm, pip, reviewed theme and notebook caches. Avoid caching the whole
`_build` directory because deleted assets can survive incremental builds.
Keep the independent shared verifier, which took at most one second in
this sample. Profile scheduled print workflows separately from Pages.

## Deployment evidence

All values are seconds. Elapsed runs from workflow creation to last update.
Gaps sum creation to first job start and the two intervals between jobs.
Build measures the named step, which varies by book and can include exports.
Each book links to its run.

| Book | Elapsed | Gaps | Build |
|---|---:|---:|---:|
| [atomicPhysicsForEveryone](https://github.com/QuadriviumPress/atomicPhysicsForEveryone/actions/runs/52407396722) | 113 | 74 | 5 |
| [beginningStatistics](https://github.com/QuadriviumPress/beginningStatistics/actions/runs/52407436273) | 105 | 45 | 17 |
| [dynamicsTextbook](https://github.com/QuadriviumPress/dynamicsTextbook/actions/runs/52407396368) | 137 | 96 | 7 |
| [energyAndHumanAmbitions](https://github.com/QuadriviumPress/energyAndHumanAmbitions/actions/runs/52407396255) | 118 | 53 | 17 |
| [generalChemistry](https://github.com/QuadriviumPress/generalChemistry/actions/runs/52407396343) | 204 | 84 | 51 |
| [generalOrganicBiologicalChemistry](https://github.com/QuadriviumPress/generalOrganicBiologicalChemistry/actions/runs/52407406155) | 115 | 57 | 18 |
| [introductoryChemistry](https://github.com/QuadriviumPress/introductoryChemistry/actions/runs/52407405874) | 158 | 96 | 16 |
| [modernClassicalMechanics](https://github.com/QuadriviumPress/modernClassicalMechanics/actions/runs/52407407358) | 204 | 118 | 23 |
| [modernPhysics](https://github.com/QuadriviumPress/modernPhysics/actions/runs/52407036940) | 114 | 23 | 20 |
| [modernPhysicsLab](https://github.com/QuadriviumPress/modernPhysicsLab/actions/runs/52407406251) | 132 | 84 | 6 |
| [musicTheory](https://github.com/QuadriviumPress/musicTheory/actions/runs/52407462046) | 168 | 124 | 7 |
| [opticsTextbook](https://github.com/QuadriviumPress/opticsTextbook/actions/runs/52407415892) | 305 | 54 | 145 |
| [physicsOfMusic](https://github.com/QuadriviumPress/physicsOfMusic/actions/runs/52407416814) | 189 | 126 | 9 |
| [physicsOfWaves](https://github.com/QuadriviumPress/physicsOfWaves/actions/runs/52407416494) | 127 | 82 | 8 |
| [principlesOfMechanics](https://github.com/QuadriviumPress/principlesOfMechanics/actions/runs/52407426398) | 186 | 139 | 5 |
| [quantumComputingForTheQuantumCurious](https://github.com/QuadriviumPress/quantumComputingForTheQuantumCurious/actions/runs/52407417787) | 191 | 137 | 5 |
| [quantumMechanics](https://github.com/QuadriviumPress/quantumMechanics/actions/runs/52407425968) | 216 | 168 | 7 |
| [thermodynamics](https://github.com/QuadriviumPress/thermodynamics/actions/runs/52407427716) | 224 | 127 | 8 |
| [understandingMusicTheory](https://github.com/QuadriviumPress/understandingMusicTheory/actions/runs/52407436679) | 194 | 151 | 5 |
| [universityPhysicsIClassicalMechanics](https://github.com/QuadriviumPress/universityPhysicsIClassicalMechanics/actions/runs/52407427102) | 197 | 152 | 6 |
| [variationalPrinciples](https://github.com/QuadriviumPress/variationalPrinciples/actions/runs/52407435817) | 173 | 115 | 11 |
