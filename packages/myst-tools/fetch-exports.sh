#!/usr/bin/env bash
# Only install complete sets. An expired artifact can fall back to a release.
set -euo pipefail
slug=${1:?Supply the export slug}
[[ "$slug" =~ ^[a-zA-Z0-9_-]+$ && ( $# == 1 || ( $# == 2 && $2 == --single ) ) ]] || exit 2
export GH_TOKEN="${GH_TOKEN:-${GITHUB_TOKEN:-}}"
repo=${GITHUB_REPOSITORY:?Supply the repository}
files=("$slug.pdf" "$slug.docx")
artifacts=("$slug-exports")
if [[ ${2:-} != --single ]]; then
  files+=("$slug-student.pdf")
  artifacts+=("$slug-docx")
fi
mkdir -p exports
temp=$(mktemp -d)
trap 'rm -rf "$temp"' EXIT
complete() {
  local file
  for file in "${files[@]}"; do
    [[ -s "$1/$file" ]] || return 1
  done
}
run=$(gh run list --repo "$repo" --workflow exports.yml --status success --limit 1 \
  --json databaseId --jq '.[0].databaseId // empty')
if [[ -n "$run" ]]; then
  ok=true
  for artifact in "${artifacts[@]}"; do
    gh run download "$run" --repo "$repo" --name "$artifact" --dir "$temp/run" || ok=false
  done
  if "$ok" && complete "$temp/run"; then
    mv "$temp/run"/* exports/
    echo "Fetched exports from run $run"
    exit 0
  fi
fi
patterns=()
for file in "${files[@]}"; do patterns+=(--pattern "$file"); done
if gh release download --repo "$repo" "${patterns[@]}" --dir "$temp/release" && complete "$temp/release"; then
  gh release download --repo "$repo" --pattern metadata.json --dir "$temp/release" || true
  mv "$temp/release"/* exports/
  echo "Fetched exports from latest release"
else
  echo "::warning::No complete export set found. Run the Exports workflow to populate downloads."
fi
