#!/usr/bin/env bash
# Run from a book root before the first MyST command in a clean build.
set -euo pipefail
revision=4c368fe4d6f73889e273b4e85a12dd7136fb50e4
digest=c0ae1c58f34e33b4c61e9d352b857a9de00724977f7bc999c663971873b31cec
parent=_build/templates/site/myst
target=$parent/book-theme
mkdir -p "$parent"
if [[ -e $target ]]; then
  if [[ -f $target/template.yml && -f $target/template.zip ]] &&
     echo "$digest  $target/template.zip" | sha256sum -c --status; then exit 0; fi
  echo "Existing theme differs. Move $target aside before installing the pinned theme." >&2
  exit 1
fi
tmp=$(mktemp -d "$parent/.theme.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
# A stalled connection must not use up the job time limit.
curl -fsSL --connect-timeout 15 --max-time 60 --retry 3 "https://github.com/myst-templates/book-theme/archive/$revision.zip" -o "$tmp/template.zip"
echo "$digest  $tmp/template.zip" | sha256sum -c -
unzip -q "$tmp/template.zip" -d "$tmp"
mv "$tmp/template.zip" "$tmp/book-theme-$revision/"
mv "$tmp/book-theme-$revision" "$target"
