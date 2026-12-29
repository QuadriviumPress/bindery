"""Render the owned files for a book from a verified minimal template."""
import argparse
import json
from pathlib import Path

from lib.myst_contract import commands
from lib.myst_infrastructure import DEPENDABOT, WORKFLOWS, render
from lib.myst_media import assets, preparation
from lib.myst_shared import BLOCKS, render_block
from lib.myst_tools import TOOLS, render_tool
from myst_drift import HOME, collect, contract, targets


def reference(template, base, profile):
    files = {}
    for name in [DEPENDABOT, *WORKFLOWS]:
        files[name] = render(name, (template / name).read_text(), profile)
    for name in TOOLS:
        files[name] = render_tool(name, (template / name).read_text(), base, profile)
    for name, source in assets(profile).items():
        files[name] = source.read_text()
    blocks = {}
    for name, (start, end, _) in BLOCKS.items():
        if name == "requirements-figures.txt" and not profile.get("figures"):
            continue
        blocks[name] = render_block(name, start + "\n" + end + "\n", profile)
    scripts = commands(base, profile)
    for key in ("build", "check", "deploy"):
        scripts[key] += " && myst-tools check-site"
    scripts.update(preparation(profile))
    return {"files": files, "blocks": blocks, "scripts": scripts}


def main():
    base, profiles = contract()
    profiles = targets(base, profiles)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--book", choices=profiles, default=base["template"])
    parser.add_argument("--root", type=Path, default=HOME.parent)
    args = parser.parse_args()
    template = args.root.resolve() / base["template"]
    row, = collect(template, base, profiles, template.name)
    if row["errors"] or row["changes"] or row["review"]:
        parser.error("Resolve template drift before generating a reference")
    print(json.dumps(reference(template, base, profiles[args.book]), sort_keys=True, indent=2))


if __name__ == "__main__":
    main()
