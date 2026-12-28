#!/usr/bin/env bash
# Test a staged release before npm publication. npm ci verifies the lockfile
# digest, so a stale package or a modified archive cannot satisfy the lock.
set -euo pipefail
cd "$(dirname "$0")/.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
for package in myst-tools myst-media; do
  (cd "packages/$package"
   npm pack --ignore-scripts --pack-destination "$tmp" --json > "$tmp/$package.json"
   jq -r '.[0] | "\(.name)@\(.version) \(.integrity)"' "$tmp/$package.json"
   npm cache add "$tmp/$(jq -er '.[0].filename' "$tmp/$package.json")")
done
