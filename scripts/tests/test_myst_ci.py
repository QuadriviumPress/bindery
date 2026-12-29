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
            steps = workflow("bindery-selfcheck.yml")["myst-catalog"]["steps"]
            integration = next(step for step in steps if step.get("id") == "list")
            self.assertEqual(set(json.loads(run(integration["run"], HOME)["books"])), selected)

    def test_audits_use_catalog_names_as_checkout_directories(self):
        for file, job in (("ci.yml", "myst-drift"), ("deploy.yml", "myst-drift"),
                          ("bindery-selfcheck.yml", "myst-integration"), ("shared-compliance-check.yml", "check")):
            steps = workflow(file)[job]["steps"]
            repo = next(s["with"]["repo"] for s in steps if s.get("uses") == ACTION)
            paths = [s["with"]["path"] for s in steps if s.get("uses", "").startswith("actions/checkout@")]
            self.assertIn("targets/" + repo, paths)
            self.assertIn("bindery", paths)

    def test_deploy_gate_and_direct_verification(self):
        deploy = workflow("deploy.yml")
        self.assertEqual(deploy["build"]["needs"], "myst-drift")
        self.assertEqual(deploy["deploy"]["needs"], "build")
        self.assertEqual(deploy["myst-drift"]["permissions"], {"contents": "read"})
        for name in ("ci.yml", "deploy.yml"):
            steps = workflow(name)["build"]["steps"]
            commands = [step.get("run") for step in steps]
            direct = commands.index("node node_modules/@quadriviumpress/myst-tools/verify-myst.mjs")
            self.assertLess(direct, commands.index("${{ inputs.build-command }}"))
            self.assertGreater(direct, commands.index("${{ inputs.install-command || 'npm ci' }}"))

    def test_weekly_fleet_audit(self):
        weekly = yaml.safe_load((HOME / ".github/workflows/shared-compliance-check.yml").read_text())
        self.assertIn("cron", weekly[True]["schedule"][0])
        steps = weekly["jobs"]["duplication"]["steps"]
        self.assertTrue(any("quire myst audit --root targets" in s.get("run", "") for s in steps))

    def test_weekly_browser_coverage(self):
        jobs = workflow("fleet-health.yml")
        script = next(s["run"] for s in jobs["matrix"]["steps"] if s.get("id") == "list")
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "matrix"
            subprocess.run(["bash", "-eo", "pipefail", "-c", script], cwd=HOME, check=True,
                           env={**os.environ, "GITHUB_OUTPUT": str(output)})
            outputs = dict(line.split("=", 1) for line in output.read_text().splitlines())
            books = json.loads(outputs["books"])
            self.assertEqual(json.loads(outputs["myst"]), [b for b in books if b["format"] == "myst"])
            self.assertIn("outputs.myst", jobs["external-links"]["strategy"]["matrix"]["book"])
        catalog = json.loads((HOME / "structure/repos.json").read_text())["repos"]
        active = {r["name"] for r in catalog if r["status"] == "active" and r["isBook"]}
        template = json.loads((HOME / "config/myst/baseline.json").read_text())["template"]
        profiles = json.loads((HOME / "config/myst/profiles.json").read_text())
        self.assertEqual({b["name"] for b in books}, active | {template})
        self.assertEqual({b["name"] for b in books if b["format"] == "myst"}, set(profiles) | {template})
        self.assertTrue(all(b["installCommand"] and b["buildCommand"] for b in books))
        steps = jobs["build"]["steps"]
        browser = next(s for s in steps if "test-myst-layout.cjs" in s.get("run", ""))
        self.assertEqual(browser["if"], "matrix.book.format == 'myst'")
        self.assertLess(next(i for i, s in enumerate(steps) if s.get("name") == "Build"), steps.index(browser))
        self.assertIn("--pages", browser["run"])
        self.assertIn("--baseline", browser["run"])
