#!/usr/bin/env bash
# Run from the book root. Both editions share the same
# intermediate TeX, so always build the full edition immediately before Word.
set -euo pipefail
# Named backends also support books without a student edition.
case "${1:-}" in
  --typst)
    shift
    exec bash "$(dirname "$0")/typst-exports.sh" "$@"
    ;;
  --notebook)
    case "${2:-all}" in
      pdf|docx|all) ;;
      *) echo "Expected pdf|docx|all" >&2; exit 2 ;;
    esac
    if [[ -f scripts/print-images.py ]]; then
      python3 scripts/print-images.py prepare
      trap 'python3 scripts/print-images.py restore' EXIT
    fi
    # pdf+tex keeps the intermediate needed for the Word edition.
    npx myst build --tex --execute
    if [[ ${2:-all} != pdf ]]; then python3 scripts/tex-to-docx.py; fi
    exit 0
    ;;
esac
slug=${1:?Missing export slug}
site=${MYST_SITE_URL:-https://quadriviumpress.github.io/${2:?Missing repository}}
unset DISPLAY WAYLAND_DISPLAY
export DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null
if [[ -f scripts/print-images.py ]]; then
  python3 scripts/print-images.py prepare
  trap 'python3 scripts/print-images.py restore' EXIT
fi
build=(npx myst build)
if [[ -f scripts/run-myst.mjs ]]; then build=(node scripts/run-myst.mjs build); fi
if [[ -f scripts/check-exports.py ]]; then build+=(--strict); fi

validate() {
  if [[ -f scripts/check-exports.py ]]; then python3 scripts/check-exports.py "$@"; fi
}
edition() {
  MYST_PRINT="$1" MYST_SITE_URL= "${build[@]}" --tex
  if [[ "$1" == student ]]; then mv "exports/$slug.pdf" "exports/$slug-student.pdf"; fi
  validate "$1"
}
chapters() {
  local chapter
  for chapter in chapters/*.md; do
    MYST_PRINT=full MYST_SITE_URL="$site" "${build[@]}" --pdf "$chapter"
  done
  validate chapters
}
word() {
  edition full
  python3 scripts/tex-to-docx.py
  validate docx
}
case "${3:-all}" in
  book) edition full ;;
  student) edition student ;;
  chapters) chapters ;;
  docx) word ;;
  pdf) edition student; edition full ;;
  all)
    edition student
    word
    chapters
    node_modules/.bin/myst-tools export-metadata write "$slug"
    ;;
  *) echo "Expected book|student|chapters|docx|pdf|all" >&2; exit 2 ;;
esac
shopt -s nullglob
outputs=(exports/*.pdf exports/*.docx)
if (( ${#outputs[@]} )); then ls -lh "${outputs[@]}"; fi
