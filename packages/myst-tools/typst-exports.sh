#!/usr/bin/env bash
# Typst and native DOCX backend. Book scripts validate editions and manage the optional cache.
set -euo pipefail

# MyST shares temporary directories and caches between output formats.
# Warm each template once before MyST exports the chapters concurrently.
# Otherwise multiple downloads can write the same ZIP at the same time.
unset DISPLAY WAYLAND_DISPLAY
export DBUS_SESSION_BUS_ADDRESS=unix:path=/dev/null
if [[ -f scripts/print-images.py ]]; then
  python3 scripts/print-images.py prepare
  trap 'python3 scripts/print-images.py restore' EXIT
fi
for spec in typst/lapreprint-typst docx/default; do
  format=${spec%/*}
  name=${spec#*/}
  dest="_build/templates/$format/myst/$name"
  if [[ ! -s "$dest/template.yml" ]]; then
    npx myst templates download "--$format" "$name" "$dest"
  fi
done
if [[ ${1:-} == --prepare-print ]]; then
  exit 0
fi

cache=scripts/build/print-cache.js
if [[ -n ${PRINT_CACHE_DIR:-} && -n ${PRINT_CACHE_KEY:-} ]] &&
   [[ $(node "$cache" key) == "$PRINT_CACHE_KEY" ]] &&
   [[ -f "$PRINT_CACHE_DIR/manifest.json" ]] &&
   node "$cache" restore "$PRINT_CACHE_DIR" "$PRINT_CACHE_KEY" &&
   node scripts/build/check-exports.js typst docx; then
  echo "Reused validated print editions"
else
  npm run pdf
  npm run docx
  if [[ -n ${PRINT_CACHE_DIR:-} && -n ${PRINT_CACHE_KEY:-} ]] &&
     [[ $(node "$cache" key) == "$PRINT_CACHE_KEY" ]]; then
    node "$cache" save "$PRINT_CACHE_DIR" "$PRINT_CACHE_KEY"
  fi
fi

npx myst build --md 2>/dev/null || echo "No MD exports configured"
npx myst build --jats 2>/dev/null || echo "No JATS exports configured"

# MyST retains old content-hashed downloads across incremental builds.
# Regenerate these derived files from the verified editions.
for dir in _build/site/public _build/html/build _build/html/_public; do
  for file in "$dir"/{chapter-*,textbook-*}.{pdf,docx}; do
    if [[ -f "$file" && ${file##*/} =~ ^(chapter-[0-9]+-.*|textbook)-[a-f0-9]{32}\.(pdf|docx)$ ]]; then
      rm -- "$file"
    fi
  done
done
npx myst build --html
npm run inject-scripts --if-present
npx myst-tools pwa

node "$(dirname "$0")/copy-exports.mjs" --required
if [[ -f scripts/build/check-downloads.js ]]; then node scripts/build/check-downloads.js; fi
