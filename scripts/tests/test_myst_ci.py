"""Exercise the CI catalog filters without network access or sibling repositories."""
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest

import yaml


HOME = Path(__file__).resolve().parents[2]
ACTION = "./bindery/.github/actions/myst-drift"


def workflow(name):
    return yaml.safe_load((HOME / ".github/workflows" / name).read_text())["jobs"]


class MystCiTests(unittest.TestCase):
    def test_catalog_routing(self):
        catalog = json.loads((HOME / "structure/repos.json").read_text())["repos"]
        base = json.loads((HOME / "config/myst/baseline.json").read_text())
        profiles = json.loads((HOME / "config/myst/profiles.json").read_text())
        weekly = workflow("shared-compliance-check.yml")
        matrix = next(step for step in weekly["matrix"]["steps"] if step.get("id") == "list")
        action = yaml.safe_load((HOME / ".github/actions/myst-drift/action.yml").read_text())
        select = next(step for step in action["runs"]["steps"] if step.get("id") == "select")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "bindery").symlink_to(HOME, target_is_directory=True)
            output = root / "output"

            def run(script, cwd, **env):
                output.write_text("")
                subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=cwd, check=True,
                               env={**os.environ, "GITHUB_OUTPUT": str(output), **env})
                return dict(line.split("=", 1) for line in output.read_text().splitlines())

            repos = json.loads(run(matrix["run"], HOME)["repos"])
            active = {entry["name"] for entry in catalog if entry["status"] == "active"}
            self.assertEqual(set(repos), active | {base["template"]})
            selected = {name for name in repos if run(select["run"], root, BOOK=name)["selected"] == "true"}
            self.assertEqual(selected, set(profiles) | {base["template"]})

    def test_audits_use_catalog_names_as_checkout_directories(self):
        for file, job in (("ci.yml", "myst-drift"), ("shared-compliance-check.yml", "check")):
            steps = workflow(file)[job]["steps"]
            repo = next(s["with"]["repo"] for s in steps if s.get("uses") == ACTION)
            paths = [s["with"]["path"] for s in steps if s.get("uses", "").startswith("actions/checkout@")]
            self.assertIn("targets/" + repo, paths)
            self.assertIn("bindery", paths)
