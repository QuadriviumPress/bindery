#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
out=$(mktemp -d)
trap 'rm -rf "$out"' EXIT
npm pack ./packages/myst-tools --ignore-scripts --pack-destination "$out"
mv "$out"/*.tgz config/myst/myst-tools.tgz
