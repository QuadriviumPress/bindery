#!/usr/bin/env bash
# Usage: scripts/release-package.sh myst-tools|myst-media|eleventy-tools|eleventy-reader --check|--publish
# Test a shared textbook package and compare it with npm.
#   --check    fail if a published version was changed without a version bump
#   --publish  the same, then publish the version if npm does not have it
set -euo pipefail
package=${1:-}
mode=${2:-}
[[ $package =~ ^(myst-(tools|media)|eleventy-(tools|reader))$ && $mode =~ ^--(check|publish)$ ]] || {
  echo "Usage: $0 myst-tools|myst-media|eleventy-tools|eleventy-reader --check|--publish" >&2
  exit 2
}
cd "$(dirname "$0")/../packages/$package"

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
  diff_output=$(npm diff --diff="$spec")
  if [[ -n $diff_output ]]; then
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
