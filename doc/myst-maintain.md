# Maintain the fleet

```sh
scripts/quire myst doctor --all
scripts/quire myst audit
scripts/quire myst report --all
python3 scripts/myst_docs.py --check
```

Report combines a fresh contract audit with the last ten local runs per task.
It writes health.html and health.json to a workspace-specific directory under
`~/.local/state/quire` or to `--output DIR`. The local history remains private.
Review revision, time and findings before relying on a result. Working-tree changes
can share the same commit. No history means the task has not been recorded here.

Review [drift and migration procedures](myst-drift.md), the [infrastructure inventory](myst-infrastructure.md)
and [preservation policy](myst-preservation.md) before synchronizing. After publishing
a new shared package, preview upgrades, roll out to canaries, verify deployments,
then expand to the fleet and close the migration. Never invent registry integrity values.
Regenerate the reference with `python3 scripts/myst_docs.py` after command or profile edits.
