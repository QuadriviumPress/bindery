# Generate an edition

```sh
scripts/quire myst generate --book modernPhysics --kind quizzes --check
scripts/quire myst generate --kind figures --all --dry-run
scripts/quire myst build --book modernPhysics --format html
scripts/quire myst build --book modernPhysics --format docx
scripts/quire myst preview --book modernPhysics
```

Generate stages tracked and nonignored working files in a temporary directory,
links the installed Node dependencies and runs the selected book generator there.
Use trusted code. Supply any licensed source inputs and the book's pinned Python
environment first. Unregistered generators are skipped in fleet runs and reported
as errors for a single book.

Inspect the returned manifest in `~/.cache/quire/generated`. The adjacent `output`
directory contains new or changed files only. Deletions appear in the change list.
Review and selectively copy intended changes, especially where chapters or figures
have manual corrections. Input hashes, revision and commands identify a cache entry.
Use `--force` after external data or environment changes. Use `--check` to reject
differences outside build scratch paths. See [source preservation](myst-preservation.md).

Build runs in the checkout. HTML uses the contract and the book's preparation hooks.
PDF and DOCX use registered npm scripts. Preview serves existing HTML on loopback
at port 8765 or `--port NUMBER`. Stop with Ctrl+C.
