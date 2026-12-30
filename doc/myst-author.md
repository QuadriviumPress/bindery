# Author a book

```sh
scripts/quire myst doctor --book modernPhysics
scripts/quire myst workspace --book modernPhysics --dry-run
scripts/quire myst edit --book modernPhysics
scripts/quire myst lint --changed --spell
scripts/quire myst fix --changed --dry-run
```

Doctor lists installed entry points and required files. Workspace adds missing VS Code
settings, extension recommendations and figure and equation snippets. It leaves
existing files intact. Edit starts MyST with the normal preparation hooks.

Lint reviews heading jumps, missing image descriptions, repeated words, raw TeX
references, simple exercise sequences and terminology. Install Hunspell with en_US
for spelling. Extend [shared vocabulary](../config/myst/editor.json) in a book's
`scripts/editor.json` with the same keys. Review findings manually. Fix removes
whitespace on otherwise empty lines outside recognized code fences. Review the diff
before committing. Use [structural checks](myst-test.md) for labels and references.

For a new original work, run `scripts/quire myst new --book myBook --title "My Book"`.
This extracts the committed starter into a new Git repository and registers a draft
in Bindery. Check authors, license, title, logo, sources and sample chapters, install
dependencies and make the initial commit. Follow [activation](add-book.md) before publication.
