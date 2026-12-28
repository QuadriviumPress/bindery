#!/usr/bin/env bash
# Test the shared MyST package and compare it with npm.
#   --check    fail if a published version was changed without a version bump
#   --publish  the same, then publish the version if npm does not have it
set -euo pipefail
cd "$(dirname "$0")/../packages/myst-tools"
mode=${1:-}
[[ $mode == --check || $mode == --publish ]] || { echo "Usage: $0 --check|--publish" >&2; exit 2; }

npm install --no-package-lock --no-audit --no-fund --ignore-scripts --loglevel=error
npm test

spec=$(node -p '(p => p.name + "@" + p.version)(require("./package.json"))')
if view=$(npm view "$spec" version --json 2>&1); then
  published=$([[ -n $view ]] && echo true || echo false)
elif grep -q E404 <<< "$view"; then
  published=false
else
  echo "$view" >&2
  exit 1
fi

if [[ $published == true ]]; then
  if [[ -n $(npm diff --diff="$spec") ]]; then
    echo "$spec is already published with different contents. Bump the version." >&2
    exit 1
  fi
  echo "$spec is published and matches this checkout."
elif [[ $mode == --publish ]]; then
  npm publish --access public --ignore-scripts
else
  npm pack --dry-run --ignore-scripts
  echo "$spec is not published yet."
fi
