"""Render the owned portions of otherwise book-specific files."""
from pathlib import Path
import yaml

CONFIG = Path(__file__).resolve().parents[2] / "config/myst"
BLOCKS = {
    ".gitignore": ("# Bindery defaults", "# End Bindery defaults", "gitignore"),
    "AGENTS.md": ("<!-- Bindery standard -->", "<!-- End Bindery standard -->", "agents.md"),
    "requirements-figures.txt": ("# Bindery renderer pins", "# End Bindery renderer pins", None),
}


def render_block(path, source, profile):
    start, end, filename = BLOCKS[path]
    if source.splitlines().count(start) != 1 or source.splitlines().count(end) != 1:
        raise ValueError(f"{path} needs exactly one {start} block")
    before, _, rest = source.partition(start + "\n")
    _, marker, after = rest.partition(end + "\n")
    if not marker:
        raise ValueError(f"{path} has misplaced or unterminated markers")
    if not filename:
        filename = f"figures/matplotlib-{profile['figures']['renderer']}.txt"
    return before + start + "\n" + (CONFIG / filename).read_text() + marker + after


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
        inputs = {"python-version": figures["python"]}
        if figures.get("headers"):
            inputs["pillow-headers"] = "true"
        caller("figures", inputs)
        require("scripts/check-figures.sh", "exec bash node_modules/@quadriviumpress/myst-tools/check-figures.sh ")
    if chapter := profile.get("smokeChapter"):
        caller("export-smoke", {"chapter": chapter})
        if not (book / chapter).is_file():
            errors.append(f"Missing smoke chapter {chapter}")
        require("scripts/smoke-exports.py", "from smoke_exports import main")
    if "h5p" in profile["capabilities"]:
        for key, cmd in (("h5p:prepare", "myst-prepare-h5p"), ("check:toolchain", "myst-tools check-toolchain")):
            if scripts.get(key) != cmd:
                errors.append(f"{key} must run {cmd}")
        for path in ("scripts/check-toolchain.mjs", "scripts/prepare-h5p.mjs", "scripts/h5p-review-fallback.mjs"):
            if (book / path).exists():
                errors.append(f"Remove local copy {path}")
    if export := profile.get("exports"):
        slug = export["name"]
        suffix = "" if export.get("docx-artifact", True) else " --single"
        require("scripts/fetch-exports.sh", f"exec node_modules/.bin/myst-tools fetch-exports {slug}{suffix}\n")
        require("scripts/tex-to-docx.py", "from tex_to_docx import main")
        if profile.get("smokeChapter"):
            require("scripts/build-exports.sh", f"exec bash node_modules/@quadriviumpress/myst-tools/build-exports.sh {slug} {book.name} ")
            require("scripts/export-metadata.mjs", "@quadriviumpress/myst-tools/export-metadata")
    return errors
