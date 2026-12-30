# Publish and verify

```sh
scripts/quire myst check --book modernPhysics --level publication
scripts/quire myst deploy --book modernPhysics --dry-run
scripts/quire myst live --book modernPhysics
```

The local check builds output without uploading. With GitHub CLI authentication,
remove `--dry-run` to dispatch the repository's deployment workflow on remote main.
This does not commit or push local edits. Wait for the workflow to finish before
checking the site. Align local HEAD with the intended release.

The shared workflow audits drift, builds, rewrites the sitemap and inventories
the final output in `publication.json`. The deployment job checks the manifest digest,
the expected commit and representative page, image, search, media, offline and
download bytes. It retries while Pages propagates. The local live command compares
against local HEAD and the site's manifest. Add `--full` to fetch every listed file.
Older sites need their first deployment with the updated workflow before this works.

On failure compare the deployed revision, job summary and asset path before rerunning.
Review [export and theme timings](archive/myst-pipeline-plan.md) separately.
