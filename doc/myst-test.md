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
