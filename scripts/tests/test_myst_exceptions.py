"""Rules that keep book exceptions from accumulating unnoticed."""
from contextlib import redirect_stdout
from datetime import date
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
TODAY = date(2027, 1, 1)


def rule(**extra):
    return {"reason": "An upstream defect breaks this book", "retireWhen": "The upstream fix has been released",
            "owner": "press", "reviewAfter": "2027-06-01", **extra}


def hook(name="prepare", **extra):
    return {"capabilities": [], "afterHtml": [name], "exceptions": {f"afterHtml/{name}": rule(**extra)}}


class ExceptionTest(unittest.TestCase):
    def setUp(self):
        self.base = json.loads((CONFIG / "baseline.json").read_text())
        self.schema = json.loads((CONFIG / "contract.schema.json").read_text())

    def problems(self, **profile):
        return "\n".join(policy.validate(self.base, {"book": {"capabilities": [], **profile}}))

    def run_report(self, profiles, **options):
        output = StringIO()
        with redirect_stdout(output):
            status = policy.report(self.base, profiles, today=TODAY, **options)
        return status, output.getvalue()

    def test_every_setting_is_classified(self):
        fields = set(self.schema["properties"]["profiles"]["additionalProperties"]["properties"])
        self.assertEqual(fields, policy.CONFIGURATION | policy.WORKAROUNDS)
        self.assertEqual(set(self.schema["$defs"]["inputs"]["properties"]), policy.INPUTS | policy.OVERRIDE_INPUTS)
        source = (HOME / "packages/myst-tools/structure.mjs").read_text()
        flags = re.search(r"const flags = \{([^}]*)\}", source)[1]
        self.assertEqual(set(re.findall(r"'(--[\w-]+)'", flags)), policy.STRICTER | policy.RELAXED)
        for flag in policy.RELAXED:
            self.check_schema({"exceptions": {policy.waiver(flag): rule()}})

    def check_schema(self, profile):
        jsonschema.validate({"baseline": self.base, "profiles": {"book": {"capabilities": [], **profile}}}, self.schema)

    def test_redundant_overrides_fail(self):
        for profile in ({"pip": False}, {"docxNavigation": False}, {"cacheVersion": "v1"},
                        {"themeColor": self.base["themeColor"].upper()}, {"hiddenPages": []},
                        {"figures": {"headers": False}}, {"exports": {"name": "b", "docx-artifact": True}},
                        {"workflows": {"deploy": {"timeout-minutes": 30}}},
                        {"workflows": {"ci": {"install-hunspell": False}}}, {"workflows": {"ci": {}}},
                        {"localStatic": ["audio"]}, {"media": ["animation"], "localStatic": ["animations"]},
                        {"exports": {"name": "b"}, "workflows": {"deploy": {"pre-build-command": "x"}}},
                        {"exceptions": {"deploy": rule(expected=self.base["commands"]["deploy"])}}):
            with self.subTest(profile=profile):
                self.assertIn("redundant", self.problems(**profile))
        self.assertEqual(self.problems(pip=True, cacheVersion="v2", themeColor="#123456",
                                       workflows={"deploy": {"timeout-minutes": 45}}), "")
        self.base["previousToolchains"] = [{k: self.base[k] for k in ("packageManager", "engines")}]
        self.assertIn("previousToolchains", self.problems())

    def test_workarounds_need_an_explanation_and_a_date(self):
        self.check_schema(hook())
        self.assertEqual(self.problems(**hook()), "")
        self.assertIn("Explain afterHtml/prepare", self.problems(afterHtml=["prepare"]))
        self.assertIn("Explain localPlugins/audio", self.problems(localPlugins=["plugins/audio.mjs"]))
        self.assertIn("Explain workflows/ci/pre-build-command",
                      self.problems(workflows={"ci": {"pre-build-command": "make"}}))
        self.assertIn("matches nothing", self.problems(exceptions={"afterHtml/gone": rule()}))
        self.assertIn("expected command", self.problems(exceptions={"start": rule()}))
        self.assertIn("invalid reviewAfter", self.problems(**hook(reviewAfter="2027-02-31")))
        for field in ("reason", "retireWhen", "owner", "reviewAfter"):
            entry = rule()
            del entry[field]
            with self.assertRaises(jsonschema.ValidationError):
                self.check_schema({"exceptions": {"afterHtml/prepare": entry}})
        with self.assertRaises(jsonschema.ValidationError):
            self.check_schema(hook(reason=" " * 30))

    def test_verifier_arguments(self):
        verify = "myst-tools verify && myst-tools structure"
        self.assertEqual(policy.relaxed({"verify": verify + " --print --no-unused-images && npm test"}), (set(), []))
        self.assertEqual(policy.relaxed({"verify": verify + " --allow-unused-footnotes"})[0],
                         {"structure/allow-unused-footnotes"})
        for bypass in (" --print || true", " --print; true", " --print #"):
            self.assertTrue(policy.relaxed({"verify": verify + bypass})[1])

    def test_expiry_window(self):
        self.assertEqual(self.run_report({"book": hook()})[0], 0)
        status, text = self.run_report({"book": hook(reviewAfter="2026-12-31")})
        self.assertEqual(status, 1)
        self.assertIn("expired 2026-12-31", text)
        status, text = self.run_report({"book": hook(reviewAfter="2027-01-10")})
        self.assertEqual(status, 0)
        self.assertIn("due in 9 days", text)
        self.assertEqual(self.run_report({"book": hook(reviewAfter="2099-01-01")})[0], 1)
        errors, review = [], []
        profiles = hook(reviewAfter="2027-01-10")
        policy.audit_book(profiles, {}, errors, review, [], TODAY)
        self.assertEqual(errors, [])
        self.assertIn("expires 2027-01-10", str(review))

    def test_unused_waiver_fails_the_report(self):
        profiles = {"book": {"capabilities": [], "exceptions": {"structure/allow-unused-footnotes": rule()}}}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "book").mkdir()
            self.assertEqual(self.run_report(profiles, root=root)[0], 1)
            manifest = root / "book" / "package.json"
            verify = "myst-tools verify && myst-tools structure"
            manifest.write_text(json.dumps({"scripts": {"verify": verify + " --allow-unused-footnotes"}}))
            self.assertEqual(self.run_report(profiles, root=root)[0], 0)
            manifest.write_text(json.dumps({"scripts": {"verify": verify}}))
            self.assertIn("no longer used", self.run_report(profiles, root=root)[1])

    def test_repeated_workarounds_are_candidates(self):
        build = self.base["commands"]["build"]
        first = {"capabilities": [], "exceptions": {"build": rule(expected="prep first-book && " + build)}}
        second = {"capabilities": ["rendered"], "exceptions": {
            "build": rule(expected="prep secondBook && " + policy.commands(self.base, {"capabilities": ["rendered"]})["build"])}}
        self.assertNotIn("Candidates", self.run_report({"firstBook": first, "other": hook()})[1])
        profiles = {"firstBook": first, "secondBook": second}
        status, text = self.run_report(profiles)
        self.assertEqual(status, 0)
        self.assertIn("`build: +prep BOOK`: firstBook, secondBook", text)
        policy.annotate(self.base, profiles)
        self.assertIn("also used by secondBook", str(first["sharedCandidates"]))

    def test_counts_against_an_earlier_revision(self):
        before = policy.register(self.base, {"a": {"afterHtml": ["prepare"]}, "b": hook()})
        status, text = self.run_report({"a": hook(), "c": hook(), "d": hook()}, before=before)
        self.assertEqual(status, 0)
        self.assertIn("3 exceptions in 3 of 3 books", text)
        self.assertIn("Change: +1 (2 added, 1 removed, 0 changed)", text)
        self.assertIn("Added `c` `afterHtml/prepare`: An upstream defect", text)
        self.assertIn("Retired `b`", text)


if __name__ == "__main__":
    unittest.main()
