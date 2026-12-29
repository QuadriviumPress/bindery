from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import myst_drift as drift
from lib import myst_sync

OFFLINE = "pwa/offline.html"


class DriftTest(unittest.TestCase):
    def test_tracked_artifacts(self):
        with tempfile.TemporaryDirectory() as tmp:
            book = Path(tmp)
            subprocess.run(["git", "init", "-q"], cwd=book, check=True)
            tracked = ["scripts/__pycache__/x.pyc", ".sass-cache/x.scssc", "notes.md~", "_build/index.html"]
            for name in tracked + ["draft.tmp", "source/input.pdf", "scripts/build/main.js", ".gitignore"]:
                path = book / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text("*.pdf\n")
            subprocess.run(["git", "add", "-f", ".", ":!draft.tmp"], cwd=book, check=True)
            self.assertCountEqual(drift.tracked_artifacts(book), tracked)

    def setUp(self):
        self.base, self.profiles = drift.contract()
        self.base.pop("toolsVersion")  # Minimal fixtures exercise individual drift rules.
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ref = self.root / "template"
        self.book = self.root / "book"
        for path, spec in self.base["files"].items():
            data = b"theme #315c8c" if path == OFFLINE else b"sample"
            if path == drift.STYLE:
                data = drift.READING.read_bytes()
            if path.startswith(".github/workflows/"):
                data = f"jobs:\n  call:\n    uses: QuadriviumPress/bindery/{path}@main\n".encode()
            spec["sha256"] = drift.sha(data)
            for directory in (self.book, self.ref):
                target = directory / path
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(data)
        self.base["files"][drift.DEPLOY]["previous"] = [drift.sha(b"legacy")]
        self.target = self.book / drift.DEPLOY
        self.target.write_bytes(b"legacy")
        pkg = {key: self.base[key] for key in ("engines", "packageManager")}
        pkg.update(private=True, scripts={**self.base["commands"], "verify": "myst-tools verify && myst-tools structure && custom", "extra": "local"},
                   devDependencies={"mystmd": self.base["pins"]["mystmd"]})
        (self.book / "package.json").write_text(json.dumps(pkg))
        (self.book / "package-lock.json").write_text(json.dumps({"packages": {
            "": pkg, "node_modules/mystmd": {"version": self.base["pins"]["mystmd"]}}}))
        (self.book / "scripts").mkdir()
        for file in ("README.md", "SOURCES.md", "AGENTS.md", "index.md"):
            (self.book / file).write_text("sample")
        (self.book / "AGENTS.md").write_text("".join(
            f"## {h}\n\n" for h in ("Standard", "Commands", "Intentional differences", "Presentation gap")))
        (self.book / "myst.yml").write_text("""extends: node_modules/@quadriviumpress/myst-tools/myst.base.yml
project:
  title: Book
  short_title: B
  license: MIT
  github: example/book
  open_access: true
  toc:
    - file: index.md
    - {file: SOURCES.md, searchable: false}
  error_rules:
    - {rule: link-resolves, severity: ignore, keys: ['{http,https}://**']}
    - {rule: doi-link-valid, severity: ignore}
site:
  template: book-theme
  nav:
    - {title: Book catalogue, url: https://quadriviumpress.github.io/}
    - {title: Sources & Attribution, url: /sources}
  options: {style: css/custom.css}
""")
        for file in (".nvmrc", ".node-version"):
            (self.book / file).write_text(self.base["engines"]["node"].removeprefix(">="))
        self.profile = {"capabilities": ["pwa"]}

    def audit(self):
        return drift.audit(self.book, self.base, self.profile, self.ref)

    def git(self, *args):
        subprocess.run(["git", "-C", self.book, *args], check=True, capture_output=True)

    def test_transition_requires_complete_set_and_keeps_editorial_gate(self):
        style = self.book / drift.STYLE
        current = style.read_bytes()
        old = b"/* old */\n" + drift.END_STYLE
        style.write_bytes(old)
        self.base["files"][drift.STYLE]["previous"] = [drift.sha(old)]
        self.base["transition"] = {
            "from": "2.0.0", "owner": "press", "reviewDate": "2999-01-01",
            "previous": {"book": {drift.STYLE: drift.sha(old), drift.DEPLOY: drift.sha(b"legacy")}},
        }
        status, output = self.ci()
        self.assertEqual(status, 0)
        self.assertIn("review by 2999-01-01", output)
        self.base["transition"]["reviewDate"] = "2000-01-01"
        self.assertEqual(self.ci()[0], 1)  # Expired transitions stop covering drift.
        self.base["transition"]["reviewDate"] = "2999-01-01"
        self.assertIn("-legacy", drift.sync(self.book, self.ref, self.audit()))
        style.write_bytes(current)
        self.assertEqual(self.ci()[0], 1)  # mixed release
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        self.assertEqual(self.ci()[0], 0)
        self.target.write_bytes(b"legacy")
        style.write_bytes(old)
        self.assertEqual(self.ci()[0], 0)  # rollback
        (self.book / "index.md").write_text(":::{figure} x.png\n:::\n")
        self.assertEqual(self.ci()[0], 1)
        (self.book / "index.md").write_text("sample")
        style.write_bytes(old + b"unknown")
        self.assertEqual(self.ci()[0], 1)
        style.write_bytes(old)
        del self.base["transition"]
        self.assertEqual(self.ci()[0], 1)

    def test_navigation_transition_and_unknown_edits(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        config = self.book / "myst.yml"
        current = config.read_text()
        old = current.replace("url: /sources", "url: /SOURCES")
        config.write_text(old)
        (self.book / "scripts/site-check.json").write_text("{}")
        previous = {name: drift.sha((self.book / name).read_bytes())
                    for name in ("SOURCES.md", "myst.yml", "scripts/site-check.json")}
        self.base["transition"] = {"from": "2.1.0", "owner": "press", "reviewDate": "2999-01-01",
                                   "previous": {"book": previous}}
        self.assertEqual(self.ci()[0], 0)
        self.assertIn("Pending 2.1.0", self.ci()[1])
        for change in (old + "# edit", current.replace("style:", "logo_url: /, style:"),
                       current.replace("searchable: false", "searchable: true"),
                       current.replace("Book catalogue", "Library")):
            config.write_text(change)
            self.assertEqual(self.ci()[0], 1)
        config.write_text(current)
        self.assertEqual(self.ci()[0], 0)
        self.assertNotIn("Pending", self.ci()[1])

    def test_rendered_commands_are_exact(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        self.profile.update(capabilities=["pwa", "rendered"])
        path = self.book / "package.json"
        package = json.loads(path.read_text())
        expected = drift.commands(self.base, self.profile)
        package["scripts"].update(expected)
        path.write_text(json.dumps(package))
        self.assertFalse(self.audit()["errors"])
        parts = expected["build"].split(" && ")
        for invalid in (parts[:1] + parts[2:], parts + parts[1:2], parts[::-1]):
            package["scripts"]["build"] = " && ".join(invalid)
            path.write_text(json.dumps(package))
            self.assertIn("package.json build", str(self.audit()["errors"]))
        for key in ("check", "deploy"):
            self.assertTrue(drift.commands(self.base, self.profile)[key].endswith("myst-tools rendered && myst-tools pwa"))

    def test_structure_check_is_required(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        path = self.book / "package.json"
        package = json.loads(path.read_text())
        for verify, valid in (("myst-tools verify && myst-tools structure --print && npm run check:project", True),
                              ("myst-tools verify && myst-tools structure || true", False),
                              ("myst-tools verify && npm run check:project", False),
                              ("myst-tools verify && npm run check:project && myst-tools structure", False),
                              ("node scripts/verify-book.mjs", False)):
            package["scripts"]["verify"] = verify
            path.write_text(json.dumps(package))
            self.assertEqual("myst-tools structure" not in str(self.audit()["errors"]), valid)

    def test_deploy_is_strict_without_external_link_checks(self):
        for capabilities in ([], ["rendered"], ["execution"]):
            command = drift.commands(self.base, {"capabilities": ["pwa", *capabilities]})
            self.assertEqual(command["deploy"], command["check"].replace(" --check-links", ""))

    def test_optional_site_tools(self):
        self.assertFalse(self.audit()["errors"])
        self.profile.update(siteCheck=True)
        errors = "\n".join(self.audit()["errors"])
        for missing in ("scripts/site-check.json", "package.json build", "package.json check"):
            self.assertIn(missing, errors)
        site = self.book / "scripts/site-check.json"
        for invalid in ({}, {"search": {"ch": 1}}, {"required": ["../bad"]},
                        {"search": {"ch": False}}, {"required": ["a"], "typo": 1}):
            site.write_text(json.dumps(invalid))
            self.assertIn("scripts/site-check.json", "\n".join(self.audit()["errors"]))
        site.write_text('{"search":{"ch":true,"sources":false}}')
        package = self.book / "package.json"
        data = json.loads(package.read_text())
        for key in ("build", "check", "deploy"):
            data["scripts"][key] += " && myst-tools check-site"
        package.write_text(json.dumps(data))
        self.assertFalse(self.audit()["errors"])
        self.profile["themeColor"] = "#abcdef"
        (self.book / OFFLINE).write_text("theme #abcdef")
        self.assertIn("themeColor", "\n".join(self.audit()["errors"]))
        site.write_text('{"search":{"ch":true,"sources":false},"themeColor":"#abcdef"}')
        self.assertFalse(self.audit()["errors"])

    def test_deployment_migration(self):
        self.git("init")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
        before = {p: p.read_bytes() for p in self.book.rglob("*") if p.is_file()
                  and ".git" not in p.parts and p != self.target}
        row = self.audit()
        self.assertIn("-legacy", drift.sync(self.book, self.ref, row))
        self.assertEqual(self.target.read_bytes(), b"legacy")
        drift.sync(self.book, self.ref, row, True)
        self.assertEqual(self.audit()["changes"], [])
        self.assertEqual(self.audit()["errors"], [])
        for path, original in before.items():
            self.assertEqual(path.read_bytes(), original)

    def test_custom_workflow_is_protected(self):
        row = self.audit()
        self.target.write_bytes(b"jobs: {}")
        with self.assertRaises(ValueError):
            drift.sync(self.book, self.ref, row, True)
        self.assertFalse(self.audit()["changes"])
        self.assertTrue(self.audit()["errors"])

    def test_untracked_workflow_is_protected(self):
        self.git("init")
        with self.assertRaises(ValueError):
            drift.sync(self.book, self.ref, self.audit(), True)
        self.assertEqual(self.target.read_bytes(), b"legacy")

    def test_branding_is_exact(self):
        self.profile["themeColor"] = "#abcdef"
        path = self.book / OFFLINE
        path.write_text("theme #abcdef")
        self.assertEqual(self.audit()["errors"], [])
        path.write_text("custom")
        self.assertTrue(self.audit()["errors"])

    def test_capability_loss_and_stale_lock(self):
        self.profile["capabilities"].append("h5p")
        path = self.book / "package-lock.json"
        path.write_text(path.read_text().replace(self.base["pins"]["mystmd"], "0.0.0"))
        errors = self.audit()["errors"]
        self.assertTrue(any("capabilities" in e for e in errors))
        self.assertTrue(any("package-lock" in e for e in errors))

    def test_profile_preserves_custom_inputs_and_rejects_drift(self):
        source = (self.ref / drift.DEPLOY).read_text() + "    with:\n      pre-build-command: npm run verify\n      build-command: npm run build\n"
        (self.ref / drift.DEPLOY).write_text(source)
        self.profile["workflows"] = {"deploy": {"pre-build-command": None, "build-command": "npm run check",
                                                "install-ipykernel": True}}
        expected = drift.render(drift.DEPLOY, source, self.profile)
        self.assertNotIn("pre-build-command", expected)
        self.assertIn("install-ipykernel: true", expected)
        self.assertIn("npm run check", expected)
        self.target.write_text(expected)
        self.assertFalse(self.audit()["errors"])
        self.target.write_text(source)
        self.assertTrue(self.audit()["errors"])

    def test_python_dependencies_need_pip_updates(self):
        (self.book / "requirements-extra.txt").touch()
        self.assertTrue(self.audit()["errors"])
        self.profile["pip"] = True
        self.assertTrue(self.audit()["errors"])
        path = drift.DEPENDABOT
        (self.book / path).write_text(drift.render(path, (self.ref / path).read_text(), self.profile))
        self.assertFalse(self.audit()["errors"])

    def test_local_node_major_is_checked(self):
        (self.book / ".node-version").write_text("18")
        self.assertTrue(any(".node-version" in e for e in self.audit()["errors"]))

    def test_skipping_tests_requires_coverage_in_verify(self):
        path = ".github/workflows/ci.yml"
        source = (self.ref / path).read_text() + "    with:\n      build-command: npm run check\n"
        (self.ref / path).write_text(source)
        (self.book / path).write_text(drift.render(path, source, self.profile))
        pkg = self.book / "package.json"
        data = json.loads(pkg.read_text())
        data["scripts"]["test"] = "node --test"
        pkg.write_text(json.dumps(data))
        self.assertTrue(any("verify must run tests" in e for e in self.audit()["errors"]))
        data["scripts"]["verify"] += " && npm test"
        pkg.write_text(json.dumps(data))
        self.assertFalse(self.audit()["errors"])
        data["scripts"]["verify"] += " && npm test"
        pkg.write_text(json.dumps(data))
        self.assertTrue(any("exactly once" in e for e in self.audit()["errors"]))

    def test_derived_workflow_inputs(self):
        profiles = drift.contract()[1]
        self.assertTrue(profiles["modernClassicalMechanics"]["workflows"]["ci"]["install-ipykernel"])
        self.assertTrue(profiles["thermodynamics"]["workflows"]["deploy"]["install-hunspell"])
        self.assertEqual(profiles["generalChemistry"]["workflows"]["deploy"]["node-options"],
                         "--max-old-space-size=6144")
        self.assertTrue(profiles["opticsTextbook"]["workflows"]["deploy"]["setup-typst"])
        self.assertFalse(any("cacheSlug" in p or "cacheVersion" in p for p in profiles.values()))

    def test_tool_migration_renders_branding_and_preflights_every_target(self):
        path = self.book / OFFLINE
        self.profile["themeColor"] = "#abcdef"
        self.base["files"][OFFLINE]["previous"] = [drift.sha(b"original")]
        path.write_bytes(b"original")
        self.git("init")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
        row = self.audit()
        self.assertEqual(set(row["changes"]), {OFFLINE, drift.DEPLOY})
        preview = drift.sync(self.book, self.ref, row, False, self.base, self.profile)
        self.assertIn("+theme #abcdef", preview)
        self.assertEqual(path.read_bytes(), b"original")
        path.write_bytes(b"local work")
        with self.assertRaises(ValueError):
            drift.sync(self.book, self.ref, row, True, self.base, self.profile)
        self.assertEqual(self.target.read_bytes(), b"legacy")
        path.write_bytes(b"original")
        drift.sync(self.book, self.ref, row, True, self.base, self.profile)
        self.assertEqual(path.read_bytes(), b"theme #abcdef")
        self.assertFalse(self.audit()["changes"])
        self.assertFalse(self.audit()["errors"])

    def test_shared_configuration(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        path = self.book / "myst.yml"
        full = drift.yaml.safe_load(path.read_text())

        def errors(**changes):
            config = {"extends": drift.BASE_CONFIG, "project": dict(full["project"]), "site": dict(full["site"])}
            del config["project"]["error_rules"], config["site"]["nav"], config["site"]["template"]
            config["project"].update(changes.get("project", {}))
            config["site"].update(changes.get("site", {}))
            config["extends"] = changes.get("extends", config["extends"])
            path.write_text(drift.yaml.safe_dump(config))
            return str(self.audit()["errors"])

        self.assertEqual(errors(), "[]")
        # A book list replaces the shared one, so an incomplete list must fail.
        self.assertIn("ignore rule", errors(project={"error_rules": [{"rule": "math-renders", "severity": "ignore"}]}))
        self.assertIn("site.nav", errors(site={"nav": [{"title": "Image credits", "url": "/credits"}]}))
        self.assertIn("must extend", errors(extends="https://example.org/base.yml"))

    def test_shared_style_migration_preserves_local_suffix(self):
        path = self.book / drift.STYLE
        old = b"/* older styles */\n" + drift.END_STYLE
        local = b"\n.player { aspect-ratio: 16 / 9; }\n"
        self.base["files"][drift.STYLE]["previous"] = [drift.sha(old)]
        path.write_bytes(old + local)
        self.git("init")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
        row = self.audit()
        self.assertIn(drift.STYLE, row["changes"])
        drift.sync(self.book, self.ref, row, True, self.base, self.profile)
        self.assertEqual(path.read_bytes(), drift.READING.read_bytes() + local)
        self.assertFalse(self.audit()["changes"])
        self.assertFalse(self.audit()["errors"])

    def test_style_guard_rejects_edited_prefix_or_disconnected_file(self):
        path = self.book / drift.STYLE
        path.write_bytes(b"/* unrecognized */\n" + drift.END_STYLE)
        self.assertTrue(self.audit()["errors"])
        path.write_bytes(drift.READING.read_bytes() + drift.END_STYLE)
        self.assertTrue(self.audit()["errors"])
        path.write_bytes(drift.READING.read_bytes())
        config = self.book / "myst.yml"
        config.write_text(config.read_text().replace(drift.STYLE, "unused.css"))
        self.assertTrue(self.audit()["errors"])

    def ci(self):
        output = StringIO()
        with redirect_stdout(output):
            status = drift.ci_report([self.audit()], self.base["version"])
        return status, output.getvalue()

    def test_ci_blocks_migration_and_unknown_drift_without_writing(self):
        status, summary = self.ci()
        self.assertEqual(status, 1)
        self.assertIn("Pending migration for " + drift.DEPLOY, summary)
        self.assertEqual(self.target.read_bytes(), b"legacy")
        self.target.write_text((self.ref / drift.DEPLOY).read_text() + "# custom\n")
        status, summary = self.ci()
        self.assertEqual(status, 1)
        self.assertIn("differs from the template", summary)

    def test_ci_reports_missing_text_and_unmatched_solution_with_locations(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        (self.book / "index.md").write_text("""![](plot.png)
:::{solution} ex:missing
:class: dropdown
:::
""")
        status, summary = self.ci()
        self.assertEqual(status, 1)
        self.assertIn("Fix index.md:1 image-missing-alt", summary)
        self.assertIn("Fix index.md:2 Unknown exercise target 'ex:missing'", summary)

    def test_ci_keeps_editorial_judgment_advisory(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        (self.book / "index.md").write_text(""":::{figure} plot.png
:alt: Figure
:::
:::{exercise}
:label: ex:one
:::
:::{solution} ex:one
:::
""")
        status, summary = self.ci()
        self.assertEqual(status, 0)
        self.assertIn("Review index.md:2 figure-weak-alt", summary)
        self.assertIn("Review index.md:7 Check visibility", summary)

    def test_relaxed_verifier_always_fails(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        path = self.book / "package.json"
        package = json.loads(path.read_text())
        package["scripts"]["verify"] = "myst-tools verify && myst-tools structure --allow-unused-footnotes"
        path.write_text(json.dumps(package))
        status, output = self.ci()
        self.assertEqual(status, 1)
        self.assertIn("relaxes a shared check", output)

    def test_missing_agents_heading_fails(self):
        (self.book / "AGENTS.md").write_text("## Standard\n")
        self.assertIn("AGENTS.md missing heading Commands", self.audit()["errors"])

    def test_required_plugins_and_exports(self):
        self.profile["media"] = ["simulation"]
        self.assertIn("shared plugins", str(self.audit()["errors"]))
        self.profile["exports"] = {"name": "book"}
        path = self.book / ".github/workflows/exports.yml"
        path.write_text("jobs: {exports: {uses: local}}")
        source = (self.ref / drift.DEPLOY).read_text() + "    with:\n      build-command: npm run deploy\n"
        (self.ref / drift.DEPLOY).write_text(source)
        self.target.write_text(source)
        # Only the pre-build step receives the Actions token for downloads.
        self.assertIn(drift.DEPLOY, str(self.audit()["errors"]))
        self.target.write_text(source + "      pre-build-command: bash scripts/fetch-exports.sh\n")
        self.assertNotIn(drift.DEPLOY, str(self.audit()["errors"]))
        self.assertIn("exports.yml workflow", str(self.audit()["errors"]))
        path.write_text("jobs:\n  exports:\n    uses: QuadriviumPress/bindery/.github/workflows/exports.yml@main\n    with: {name: book}\n")
        self.assertNotIn("exports.yml", str(self.audit()["errors"]))

    def test_site_coverage(self):
        self.profile.update(siteCheck=True, hiddenPages=["answers"], requiredAssets=["audio/player.js"])
        site = self.book / "scripts/site-check.json"
        site.write_text('{"search":{"ch":true,"sources":false}}')
        row = self.audit()
        self.assertIn("answers", str(row["errors"]))
        self.assertIn("audio/player.js", str(row["errors"]))
        site.write_text('{"search":{"ch":true,"answers":false,"sources":false},"required":["audio/player.js"],"staticDirs":["audio"]}')
        self.assertNotIn("scripts/site-check.json", str(self.audit()["errors"]))

    def test_style_from_earlier_release_needs_a_migration(self):
        self.target.write_bytes((self.ref / drift.DEPLOY).read_bytes())
        old = b"/* earlier */\n" + drift.END_STYLE
        (self.book / drift.STYLE).write_bytes(old + b"local")
        self.assertEqual(self.ci()[0], 1)
        with patch.object(drift, "READING_HISTORY", [drift.sha(old)]):
            self.assertEqual(self.ci()[0], 1)
            self.base["migration"] = {"target": self.base["version"], "owner": "press", "deadline": "2999-01-01",
                                 "repositories": ["book"], "packages": {drift.PACKAGE: {"from": "2.0.0", "to": "2.1.0"}}}
            status, output = self.ci()
        self.assertEqual(status, 0)
        self.assertIn("earlier shared reading styles", output)

    def test_reviewed_pins_require_consistent_lock(self):
        self.base["previousPins"] = {"mystmd": [self.base["pins"]["mystmd"]]}
        self.base["pins"]["mystmd"] = "9.0.0"
        row = self.audit()
        self.assertFalse(row["errors"])
        self.assertEqual(row["upgrades"], {"mystmd": "9.0.0"})
        self.assertIn("package-lock.json", row["changes"])
        lock = self.book / "package-lock.json"
        data = json.loads(lock.read_text())
        data["packages"]["node_modules/mystmd"]["version"] = "0.0.0"
        lock.write_text(json.dumps(data))
        self.assertIn("package-lock.json", str(self.audit()["errors"]))
        self.base["previousPins"] = {}
        self.assertIn("package.json mystmd", str(self.audit()["errors"]))

    def test_reviewed_toolchain_requires_both_node_files(self):
        self.base["previousToolchains"] = [{k: self.base[k] for k in ("engines", "packageManager")}]
        self.base["engines"] = {"node": ">=28", "npm": ">=12"}
        row = self.audit()
        self.assertFalse(row["errors"])
        for path in (".nvmrc", ".node-version", "package.json", "package-lock.json"):
            self.assertIn(path, row["changes"])
        (self.book / ".nvmrc").write_text("20")
        self.assertIn(".nvmrc", str(self.audit()["errors"]))

    def test_fleet_preflight_stops_before_first_write(self):
        self.git("init")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
        other = self.root / "other"
        subprocess.run(["git", "clone", "-q", self.book, other], check=True)
        (other / drift.DEPLOY).write_bytes(b"local work")
        updates = {(book, drift.DEPLOY): ((book / drift.DEPLOY).read_bytes(), b"new")
                   for book in (self.book, other)}
        with self.assertRaisesRegex(ValueError, "dirty"):
            drift.apply(updates)
        self.assertEqual(self.target.read_bytes(), b"legacy")
        self.assertEqual((other / drift.DEPLOY).read_bytes(), b"local work")

    def test_failed_write_restores_prior_targets(self):
        self.git("init")
        self.git("add", ".")
        self.git("-c", "user.name=Test", "-c", "user.email=test@example.org", "commit", "-m", "fixture")
        updates = {(self.book, name): ((self.book / name).read_bytes(), b"new")
                   for name in (drift.DEPLOY, OFFLINE)}
        replace = myst_sync.replace

        def fail_second(path, data):
            if path == self.book / OFFLINE:
                raise OSError("write failed")
            replace(path, data)

        with patch.object(myst_sync, "replace", fail_second), self.assertRaisesRegex(OSError, "write failed"):
            drift.apply(updates)
        self.git("diff", "--exit-code")
