#!/usr/bin/env bash
# Restore or approve the reference screenshots for one MyST book.
#   visual-reference.sh restore BOOK DIR          download the approved set and check its hash
#   visual-reference.sh approve BOOK RUN_ID       approve the candidate from a fleet-health run
# See "Reviewing visual changes" in doc/myst-drift.md.
set -euo pipefail
home="$(cd "$(dirname "$0")/.." && pwd)"
manifest="${VISUAL_MANIFEST:-$home/config/myst/visual-references.json}"
repo=QuadriviumPress/bindery
usage() { sed -n '2,5s/^# \{0,1\}//p' "$0" >&2; exit 2; }
[[ $# -eq 3 && "$2" =~ ^[A-Za-z0-9-]+$ ]] || usage
book="$2"
release="$(jq -r .release "$manifest")"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT

case "$1" in
  restore)
    # Exit 3 means nobody has approved a set for this book yet.
    file="$(jq -r --arg b "$book" '.books[$b].file // empty' "$manifest")"
    [[ -n "$file" ]] || { echo "No approved reference for $book"; exit 3; }
    gh release download "$release" --repo "$repo" --pattern "$file" --dir "$work"
    echo "$(jq -r --arg b "$book" '.books[$b].sha256' "$manifest")  $work/$file" | sha256sum --check --status ||
      { echo "The reference for $book does not match its recorded hash" >&2; exit 1; }
    mkdir -p "$3"
    tar -xzf "$work/$file" -C "$3"
    ;;
  approve)
    [[ "$3" =~ ^[0-9]+$ ]] || usage
    gh run download "$3" --repo "$repo" --name "reader-$book" --dir "$work/new"
    [[ -f "$work/new/environment.json" && -f "$work/new/source.txt" ]] ||
      { echo "Run $3 has no complete candidate for $book" >&2; exit 1; }
    [[ ! -f "$work/new/$book/failure.png" ]] || { echo "The run stopped early. Fix that first." >&2; exit 1; }
    find "$work/new" \( -name '*.before.png' -o -name '*.diff.png' \) -delete
    review="$(mktemp -d)"
    cp -r "$work/new/." "$review"
    echo "Look at every image in $review"
    read -r -p "Type the book name to approve these images: " answer
    [[ "$answer" == "$book" ]] || { echo "Not approved"; exit 1; }
    file="$book-$3.tar.gz"
    tar -czf "$work/$file" -C "$work/new" .
    gh release view "$release" --repo "$repo" >/dev/null 2>&1 ||
      gh release create "$release" --repo "$repo" --latest=false --title "MyST visual references" \
        --notes "Approved screenshots for the weekly browser check. Hashes are in config/myst/visual-references.json."
    gh release upload "$release" "$work/$file" --repo "$repo"
    jq --arg b "$book" --arg f "$file" --arg h "$(sha256sum "$work/$file" | cut -d' ' -f1)" \
      --arg s "$(cat "$work/new/source.txt")" --arg v "$(jq -r .browser "$work/new/environment.json")" \
      --arg d "$(date -u +%F)" \
      '.books[$b] = {file: $f, sha256: $h, source: $s, browser: $v, approved: $d}' "$manifest" > "$work/m.json"
    cp "$work/m.json" "$manifest"
    echo "Commit $manifest to finish."
    ;;
  *) usage ;;
esac
