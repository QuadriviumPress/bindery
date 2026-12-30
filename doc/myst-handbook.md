# MyST publishing handbook

Use Python 3.11 or newer with PyYAML and jsonschema, Git, Node 26 and npm 11.
Install dependencies with `npm ci` in Bindery and in the books you work on.
Run these examples from Bindery. Replace `scripts/quire` with `quire` if linked on your PATH.

- [Author a book](myst-author.md)
- [Generate an edition](myst-generate.md)
- [Test a change](myst-test.md)
- [Publish and verify](myst-publish.md)
- [Maintain the fleet](myst-maintain.md)
- [Generated command and capability reference](myst-commands.md)

Select one repository with `--book NAME`, all active books with `--all`, or local changes with
`--changed`. The template is available by name. The change selector includes untracked,
nonignored files and compares each checkout with its own HEAD or `--base REF`.
Use `--root PATH` for another parent directory. Use `--json` for machine-readable results
and `--dry-run` to avoid execution and history writes. A failed book gives a nonzero exit
after the remaining selected books have run. The older audit and migration commands
retain their own options under `scripts/quire myst --help`.

## Historical plans

[Convergence](archive/myst-convergence-plan.md), [alignment](archive/myst-book-alignment-plan.md)
and [pipeline measurements](archive/myst-pipeline-plan.md) record earlier decisions.
