#!/usr/bin/env bash
# Rebuild in isolation so checks never overwrite a contributor's illustrations.
set -euo pipefail
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
python3 - <<'PY'
from pathlib import Path
import matplotlib
pin = next(line.split("==")[1] for line in Path("requirements-figures.txt").read_text().splitlines()
           if line.startswith("matplotlib=="))
if matplotlib.__version__ != pin:
    raise SystemExit(f"Expected Matplotlib {pin}, found {matplotlib.__version__}. Install requirements-figures.txt.")
PY
original="$PWD/images"
cp -a scripts images "$work/"
if [[ -f visual-style/style.json ]]; then
  mkdir "$work/visual-style"
  cp visual-style/style.json "$work/visual-style/"
fi
cd "$work"
export MPLCONFIGDIR="$work/.matplotlib"
(( $# > 0 )) || { echo "No figure generators supplied" >&2; exit 2; }
for script in "$@"; do python3 "$script"; done
# A reviewed illustration may have manual changes. Accept only an exact pair
# of recorded digests and remove the entry once the generator catches up.
if [[ -f scripts/figures/reviewed.json ]]; then
  python3 - "$original" <<'PYTHON'
import hashlib
import json
from pathlib import Path
import sys

for name, pair in json.loads(Path("scripts/figures/reviewed.json").read_text()).items():
    if Path(name).name != name or not name.endswith(".svg"):
        raise SystemExit(f"Invalid illustration name {name}")
    original = (Path(sys.argv[1]) / name).read_bytes()
    target = Path("images") / name
    generated = target.read_bytes()
    if original == generated or pair != {key: hashlib.sha256(data).hexdigest()
                                        for key, data in (("published", original), ("generated", generated))}:
        raise SystemExit(f"Review {name} and update or retire its reviewed.json entry")
    target.write_bytes(original)
    print(f"Preserved reviewed illustration {name}")
PYTHON
fi
diff -Zqr "$original" images
echo "Generated figures match their committed outputs."
