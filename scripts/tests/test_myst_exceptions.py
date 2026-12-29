"""Rules that keep book exceptions out of the MyST fleet."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest

import jsonschema

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from lib import myst_exceptions as policy

HOME = Path(__file__).resolve().parents[2]
CONFIG = HOME / "config/myst"
VERIFY = "myst-tools verify && myst-tools structure"


class ExceptionTest(unittest.TestCase):
    def setUp(self):
        self.base = json.loads((CONFIG / "baseline.json").read_text())
        self.schema = json.loads((CONFIG / "contract.schema.json").read_text())
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def problems(self, **profile):
        return "\n".join(policy.validate(self.base, {"book": {"capabilities": [], **profile}}))

    def check_schema(self, profile):
        jsonschema.validate({"baseline": self.base, "profiles": {"book": {"capabilities": [], **profile}}}, self.schema)

    def run_report(self, profiles, **options):
        output = StringIO()
        with redirect_stdout(output):
            status = policy.report(profiles, **options)
        return status, output.getvalue()

    def test_every_setting_is_classified(self):
        fields = set(self.schema["properties"]["profiles"]["additionalProperties"]["properties"])
        self.assertEqual(fields, policy.CONFIGURATION)
        source = (HOME / "packages/myst-tools/structure.mjs").read_text()
        flags = re.search(r"const flags = \{([^}]*)\}", source)[1]
        self.assertEqual(set(re.findall(r"'(--[\w-]+)'", flags)), policy.STRICTER | policy.RELAXED)

    def test_new_exceptions_fail(self):
        for profile in ({"afterHtml": ["prepare"]}, {"localPlugins": ["plugins/audio.mjs"]},
                        {"workflows": {"ci": {"pre-build-command": "make"}}},
                        {"exceptions": {"start": {"expected": "node start.js"}}}):
            with self.subTest(profile=profile):
                self.assertIn("exceptions are retired", self.problems(**profile))
                with self.assertRaises(jsonschema.ValidationError):
                    self.check_schema(profile)

    def test_redundant_settings_fail(self):
        for profile in ({"docxNavigation": False}, {"themeColor": self.base["themeColor"].upper()},
                        {"hiddenPages": []}, {"localStatic": ["audio"]},
                        {"media": ["animation"], "localStatic": ["animations"]}):
            with self.subTest(profile=profile):
                self.assertIn("redundant", self.problems(**profile))
        self.assertEqual(self.problems(docxNavigation=True, themeColor="#123456"), "")
        self.base["previousToolchains"] = [{k: self.base[k] for k in ("packageManager", "engines")}]
        self.assertIn("previousToolchains", self.problems())

    def test_verification_cannot_be_weakened(self):
        self.assertEqual(policy.relaxed({"verify": VERIFY + " --print --no-unused-images && npm run x -- --quiet"}), [])
        self.assertIn("relaxes", str(policy.relaxed({"verify": VERIFY + " --allow-unused-footnotes"})))
        for bypass in (" --print || true", " --print; true", " --print #", " && node x || true",
                       " && node x; exit 0", " && true", " && ! node x", " && npm run x"):
            with self.subTest(bypass=bypass):
                self.assertTrue(policy.relaxed({"verify": VERIFY + bypass, "x": "node x | tee log"}))

    def test_managed_commands_and_hooks(self):
        profile = {"capabilities": ["pwa"], "media": ["animation", "h5p"]}
        scripts = {**policy.commands(self.base, profile), **policy.preparation(profile), "verify": VERIFY,
                   "test": "npm run check", "clean": "myst clean", "check:project": "node scripts/x.mjs"}
        self.assertEqual(policy.command_errors(self.base, profile, scripts), [])
        for key, command in (("setup-pwa", "myst-tools pwa"), ("html", "myst build --html"),
                             ("again", "npm run check:toolchain")):
            self.assertIn("duplicates", str(policy.command_errors(self.base, profile, {**scripts, key: command})))
        for key in ("preverify", "posttest", "preh5p:prepare", "predeploy"):
            self.assertIn("lifecycle hook", str(policy.command_errors(self.base, profile, {**scripts, key: "node x"})))

    def test_error_rules_follow_capabilities(self):
        plain = {"capabilities": []}
        printing = {"capabilities": ["pdf", "docx"], "media": ["export"], "exports": {"name": "book"}}
        shared = [{"rule": "link-resolves", "severity": "ignore", "keys": [policy.EXTERNAL]},
                  {"rule": "doi-link-valid", "severity": "ignore"}]
        exports = [{"id": "static-action-file-copied", "severity": "warn"},
                   {"id": "tex-renders", "paths": ["chapters/*.md"], "severity": "warn"}]
        self.assertEqual(policy.rule_errors(plain, shared), [])
        self.assertEqual(policy.rule_errors(printing, shared + exports), [])
        self.assertEqual(len(policy.rule_errors(plain, exports)), 2)
        for rule in ({"rule": "math-renders", "severity": "warn"}, {"rule": "link-resolves", "severity": "ignore"},
                     {"rule": "link-resolves", "severity": "ignore", "keys": ["**"]},
                     {"id": "tex-renders", "severity": "ignore"}):
            self.assertTrue(policy.rule_errors(printing, [rule]))

    def test_only_declared_workflows(self):
        folder = self.root / ".github/workflows"
        folder.mkdir(parents=True)
        profile = {"capabilities": ["figures"], "figures": {"python": "3.14"}}
        caller = "jobs:\n  check: {uses: shared}\n"
        (folder / "figures.yml").write_text(caller + "  visuals: {steps: []}\n")
        scripts = {"check:visuals": "node visuals.mjs"}
        self.assertEqual(policy.workflow_errors(self.root, profile, scripts), [])
        self.assertTrue(policy.workflow_errors(self.root, profile, {}))
        for text in (caller + "  visuals: {continue-on-error: true, steps: []}\n",
                     "jobs:\n  check: {uses: shared, if: false}\n", caller + "  other: {uses: local}\n"):
            (folder / "figures.yml").write_text(text)
            self.assertTrue(policy.workflow_errors(self.root, profile, scripts))
        (folder / "figures.yml").write_text(caller)
        (folder / "custom.yml").write_text(caller)
        self.assertIn("custom.yml", str(policy.workflow_errors(self.root, profile, scripts)))

    def test_no_local_copies_of_shared_modules(self):
        (self.root / "scripts").mkdir()
        (self.root / "scripts/pwa.mjs").write_bytes((policy.SOURCE / "setup-pwa.mjs").read_bytes())
        self.assertTrue(policy.copy_errors(self.root, {"capabilities": []}))
        (self.root / "scripts/pwa.mjs").unlink()
        (self.root / "scripts/keyboard.mjs").write_text("edited")
        self.assertTrue(policy.copy_errors(self.root, {"capabilities": []}))
        self.assertFalse(policy.copy_errors(self.root, {"capabilities": ["keyboard"]}))
        (self.root / "scripts/keyboard.mjs").unlink()
        (self.root / "requirements-figures.txt").write_text(
            "# Bindery renderer pins\nnumpy==1\n# End Bindery renderer pins\nNumpy==2\n")
        self.assertIn("numpy", str(policy.copy_errors(self.root, {"figures": {"renderer": "3.11.2"}})))

    def test_report(self):
        profiles = {"book": {"capabilities": []}}
        before = policy.register({"book": {"afterHtml": ["prepare"], "exceptions": {"afterHtml/prepare": {}}}})
        status, text = self.run_report(profiles, before=before)
        self.assertEqual(status, 0)
        self.assertIn("0 exceptions in 0 of 1 books", text)
        self.assertIn("Retired `book` `afterHtml/prepare`", text)
        self.assertEqual(self.run_report(profiles, root=self.root)[0], 1)
        (self.root / "book").mkdir()
        (self.root / "book/package.json").write_text(json.dumps({"scripts": {"verify": VERIFY + " --allow-unused-footnotes"}}))
        status, text = self.run_report(profiles, root=self.root)
        self.assertEqual(status, 1)
        self.assertIn("1 exceptions in 1 of 1 books", text)


if __name__ == "__main__":
    unittest.main()
