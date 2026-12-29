"""Render the infrastructure files owned by the MyST contract."""
from pathlib import Path

DEPENDABOT = ".github/dependabot.yml"
CONFIG = Path(__file__).resolve().parents[2] / "config"
PIP = CONFIG / "dependabot-pip.yml"
WORKFLOWS = {f".github/workflows/{kind}.yml": kind for kind in ("ci", "deploy")}


def render(path, template, profile):
    if path == DEPENDABOT and profile.get("pip"):
        pip = PIP.read_text().split("updates:\n", 1)[1]
        if figures := profile.get("figures"):
            # Bindery owns these pins, so a bump in one book would fail its drift check.
            pins = (CONFIG / f"myst/figures/matplotlib-{figures['renderer']}.txt").read_text()
            pip += "    # Pinned by the renderer profile in Bindery.\n    ignore:\n"
            pip += "".join(f"      - dependency-name: {line.split('==')[0]}\n" for line in pins.splitlines())
        return template + pip
    kind = WORKFLOWS.get(path)
    options = profile.get("workflows", {}).get(kind, {})
    # Only the pre-build step has access to the Actions artifact token.
    if kind == "deploy" and "exports" in profile:
        options = {**options, "pre-build-command": "bash scripts/fetch-exports.sh"}
    if not options:
        return template
    # These two template callers end with a flat, single-job input mapping.
    header, inputs = template.rsplit("    with:\n", 1)
    defaults = dict(line.strip().split(": ", 1) for line in inputs.splitlines())
    for name, value in options.items():
        if value is None:
            if name not in defaults:
                raise ValueError(f"Remove redundant {kind} input {name}: null from profiles.json")
            del defaults[name]
        else:
            defaults[name] = str(value).lower() if isinstance(value, bool) else str(value)
    return header + "    with:\n" + "".join(f"      {k}: {v}\n" for k, v in defaults.items())
