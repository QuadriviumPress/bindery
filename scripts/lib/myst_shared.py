"""Render the owned portions of otherwise book-specific files."""
import json
from pathlib import Path
import yaml

CONFIG = Path(__file__).resolve().parents[2] / "config/myst"
BLOCKS = {
    ".gitignore": ("# Bindery defaults", "# End Bindery defaults", "gitignore"),
    "AGENTS.md": ("<!-- Bindery standard -->", "<!-- End Bindery standard -->", "agents.md"),
    "requirements-figures.txt": ("# Bindery renderer pins", "# End Bindery renderer pins", None),
}


def renderer_pins(figures):
    base = (CONFIG / f"figures/matplotlib-{figures['renderer']}.txt").read_text()
    deps = json.loads((CONFIG / "figures/dependencies.json").read_text())
    # The patched source build needs JPEG and zlib headers in the reusable workflow.
    return base + "".join(deps[key] + "\n" for key in ["pillowSource", *figures.get("extras", [])])


def render_block(path, source, profile):
    start, end, filename = BLOCKS[path]
    if source.splitlines().count(start) != 1 or source.splitlines().count(end) != 1:
        raise ValueError(f"{path} needs exactly one {start} block")
    before, _, rest = source.partition(start + "\n")
    _, marker, after = rest.partition(end + "\n")
    if not marker:
        raise ValueError(f"{path} has misplaced or unterminated markers")
    body = (CONFIG / filename).read_text() if filename else renderer_pins(profile["figures"])
    return before + start + "\n" + body + marker + after


def adapter_errors(book, profile, scripts):
    errors = []

    def caller(kind, inputs):
        path = f".github/workflows/{kind}.yml"
        workflow = yaml.load((book / path).read_text(), Loader=yaml.BaseLoader)
        uses = f"QuadriviumPress/bindery/{path}@main"
        jobs = [job for job in workflow["jobs"].values() if job.get("uses") == uses]
        if len(jobs) != 1 or jobs[0].get("with") != inputs or "pull_request" not in workflow["on"]:
            errors.append(f"{path} must call {uses} with {inputs} on pull requests")

    def require(path, command):
        if command not in (book / path).read_text():
            errors.append(f"{path} must use {command}")

    if figures := profile.get("figures"):
        inputs = {"python-version": figures["python"], "pillow-headers": "true"}
        caller("figures", inputs)
        require("scripts/check-figures.sh", "exec bash node_modules/@quadriviumpress/myst-tools/check-figures.sh ")
    if chapter := profile.get("smokeChapter"):
        caller("export-smoke", {"chapter": chapter})
        if not (book / chapter).is_file():
            errors.append(f"Missing smoke chapter {chapter}")
        require("scripts/smoke-exports.py", "from smoke_exports import main")
    if "h5p" in profile["capabilities"]:
        from .myst_media import preparation
        prepare = preparation(profile).get("h5p:prepare", "myst-prepare-h5p")
        for key, cmd in (("h5p:prepare", prepare), ("check:toolchain", "myst-tools check-toolchain")):
            if scripts.get(key) != cmd:
                errors.append(f"{key} must run {cmd}")
        for path in ("scripts/check-toolchain.mjs", "scripts/prepare-h5p.mjs", "scripts/h5p-review-fallback.mjs"):
            if (book / path).exists():
                errors.append(f"Remove local copy {path}")
    backend = "exec bash node_modules/@quadriviumpress/myst-tools/build-exports.sh"
    if profile.get("workflows", {}).get("deploy", {}).get("setup-typst"):
        require("scripts/deploy-site.sh", f'{backend} --typst "$@"')
        require("scripts/build/copy-export-files.js", "@quadriviumpress/myst-tools/copy-exports")
        if scripts.get("copy-exports") != "node scripts/build/copy-export-files.js":
            errors.append("copy-exports must use the shared download copier")
    if "execution" in profile.get("capabilities", []) and "exports" in profile:
        require("scripts/build-exports.sh", f'{backend} --notebook "$@"')
    if export := profile.get("exports"):
        slug = export["name"]
        suffix = "" if export.get("docx-artifact", True) else " --single"
        require("scripts/fetch-exports.sh", f"exec node_modules/.bin/myst-tools fetch-exports {slug}{suffix}\n")
        require("scripts/tex-to-docx.py", "from tex_to_docx import main")
        if profile.get("smokeChapter"):
            require("scripts/build-exports.sh", f"exec bash node_modules/@quadriviumpress/myst-tools/build-exports.sh {slug} {book.name} ")
            require("scripts/export-metadata.mjs", "@quadriviumpress/myst-tools/export-metadata")
    return errors
