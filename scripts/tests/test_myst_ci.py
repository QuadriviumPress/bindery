"""Exercise the CI catalog filters without network access or sibling repositories."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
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
            setup = next(i for i, step in enumerate(steps) if step.get("id") == "setup")
            self.assertLess(setup, direct)
            task = "check" if name == "ci.yml" else "deploy"
            self.assertIn(f"inputs.build-command != 'npm run {task}'", steps[direct]["if"])
            self.assertTrue(steps[setup]["uses"].endswith("/book-setup@main"))
            action = yaml.safe_load((HOME / ".github/actions/book-setup/action.yml").read_text())
            stages = action["runs"]["steps"]
            self.assertIn("${{ inputs.install-command || 'npm ci' }}", [s.get("run") for s in stages])
            self.assertTrue(all("shell" in s for s in stages if "run" in s))

    def test_deploy_writes_public_sitemap_addresses(self):
        steps = workflow("deploy.yml")["build"]["steps"]
        names = [step.get("name") for step in steps]
        index = names.index("Write public addresses in the sitemap")
        self.assertGreater(index, names.index("Build"))
        self.assertLess(index, names.index("Upload Pages artifact"))
        self.assertIn("steps.pages.outputs", steps[index]["env"]["SITE_URL"])
        self.assertEqual(steps[names.index("Setup Pages")]["id"], "pages")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "one").mkdir()
            for page in ("index.html", "one/index.html"):
                (root / page).write_text("")
            sitemap, robots = root / "sitemap.xml", root / "robots.txt"

            def run():
                return subprocess.run([sys.executable, "-c", steps[index]["run"]], capture_output=True, text=True,
                                      env={**os.environ, "SITE_URL": "http://example.org/book/", "SITE_DIR": tmp})

            for host in ("http://pre.render", "http://localhost:3000"):
                sitemap.write_text(f'<x href="{host}/s.xsl"/><loc>{host}</loc><loc>{host}/one</loc>')
                robots.write_text(f"Sitemap: {host}/sitemap.xml\n")
                for _ in range(2):  # a second run changes nothing
                    self.assertEqual(run().returncode, 0)
                    self.assertEqual(sitemap.read_text(), '<x href="https://example.org/book/s.xsl"/>'
                                     "<loc>https://example.org/book/</loc><loc>https://example.org/book/one/</loc>")
                    self.assertEqual(robots.read_text(), "Sitemap: https://example.org/book/sitemap.xml\n")
            sitemap.write_text("<loc>http://pre.render/gone</loc>")
            self.assertIn("/gone/", run().stderr)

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
        # A run must never approve its own screenshots.
        self.assertFalse([s for s in steps if "actions/cache" in s.get("uses", "")])

    def test_visual_reference_restore(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "set.tar.gz").write_bytes(subprocess.run(
                ["tar", "-czf", "-", "-C", str(HOME / "config/myst"), "baseline.json"],
                check=True, capture_output=True).stdout)
            digest = hashlib.sha256((tmp / "set.tar.gz").read_bytes()).hexdigest()
            gh = tmp / "gh"
            gh.write_text(f'#!/bin/bash\ncp {tmp}/set.tar.gz "${{@: -1}}"\n')
            gh.chmod(0o755)
            manifest = tmp / "manifest.json"
            for books, book, code in [({}, "one", 3),
                                      ({"one": {"file": "set.tar.gz", "sha256": digest}}, "one", 0),
                                      ({"one": {"file": "set.tar.gz", "sha256": "0" * 64}}, "one", 1)]:
                manifest.write_text(json.dumps({"release": "refs", "books": books}))
                done = subprocess.run(["bash", str(HOME / "scripts/visual-reference.sh"), "restore", book, str(tmp / "out")],
                                      env={**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "VISUAL_MANIFEST": str(manifest)},
                                      capture_output=True, text=True)
                self.assertEqual(done.returncode, code, done.stderr)
            self.assertTrue((tmp / "out/baseline.json").exists())

    def test_visual_reference_approve(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            (tmp / "run/one").mkdir(parents=True)
            (tmp / "run/one/page.png").write_text("image")
            (tmp / "run/environment.json").write_text('{"browser": "1.0"}')
            (tmp / "run/source.txt").write_text("abc\n")
            (tmp / "store").mkdir()
            gh = tmp / "gh"
            gh.write_text(f"""#!/bin/bash
case "$1 $2" in
  "run download") mkdir -p "${{@: -1}}"; cp -r {tmp}/run/. "${{@: -1}}" ;;
  "release upload") cp "$4" {tmp}/store/ ;;
  "release download") cp {tmp}/store/* "${{@: -1}}" ;;
esac
""")
            gh.chmod(0o755)
            manifest = tmp / "manifest.json"
            manifest.write_text('{"release": "refs", "books": {}}')

            def call(*args, answer=""):
                return subprocess.run(["bash", str(HOME / "scripts/visual-reference.sh"), *args], input=answer,
                                      env={**os.environ, "PATH": f"{tmp}:{os.environ['PATH']}", "TMPDIR": str(tmp),
                                           "VISUAL_MANIFEST": str(manifest)},
                                      capture_output=True, text=True)

            self.assertEqual(call("approve", "one", "7", answer="no\n").returncode, 1)
            self.assertEqual(json.loads(manifest.read_text())["books"], {})
            done = call("approve", "one", "7", answer="one\n")
            self.assertEqual(done.returncode, 0, done.stderr)
            self.assertEqual(json.loads(manifest.read_text())["books"]["one"]["browser"], "1.0")
            self.assertEqual(call("restore", "one", str(tmp / "out")).returncode, 0)
            self.assertTrue((tmp / "out/one/page.png").exists())
