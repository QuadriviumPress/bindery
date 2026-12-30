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
        export = profile["exports"]
        suffix = "" if export.get("docx-artifact", True) else " --single"
        command = f"node_modules/.bin/myst-tools fetch-exports {export['name']}{suffix}"
        options = {**options, "pre-build-command": command}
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


def derive(profile):
    """Translate reader features and production requirements into workflow inputs."""
    caps = profile["capabilities"]
    common, deploy = {}, {}
    if "figures" in caps:
        profile["figures"] = {"renderer": "3.11.2", "python": "3.14",
                              "extras": profile.get("figureExtras", [])}
    elif "figureExtras" in profile:
        raise ValueError("figureExtras requires figures")
    if profile.get("pythonSources") and set(caps) & {"figures", "execution"}:
        raise ValueError("Python coverage is already enabled")
    if "execution" in caps:
        common["install-ipykernel"] = True
        if "exports" in profile:
            # The notebook backend produces one PDF and bundles its DOCX with it.
            profile["exports"]["docx-artifact"] = False
    if profile.get("spelling"):
        common["install-hunspell"] = True
    if profile.get("printBackend") == "typst":
        if not {"pdf", "docx"} <= set(caps):
            raise ValueError("Typst requires PDF and Word output")
        deploy.update({"setup-typst": True, "timeout-minutes": 45})
    if profile.get("printBackend") == "xelatex":
        if "pdf" not in caps:
            raise ValueError("XeLaTeX requires PDF output")
        deploy["install-command"] = (
            "npm ci && sudo apt-get update && sudo apt-get install -y --no-install-recommends "
            "texlive-xetex texlive-latex-extra texlive-plain-generic texlive-fonts-recommended lmodern latexmk poppler-utils"
        )
    if size := profile.get("memory"):
        deploy["node-options"] = f"--max-old-space-size={size * 1024}"
    if common or deploy:
        profile["workflows"] = {"deploy": {**common, **deploy}}
        if common:
            profile["workflows"]["ci"] = common
    if "figures" in caps or "execution" in caps or profile.get("pythonSources"):
        profile["pip"] = True
