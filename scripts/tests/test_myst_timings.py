import importlib.util
from pathlib import Path
import unittest
import subprocess

import yaml

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("timings", ROOT / "scripts/myst_timings.py")
timings = importlib.util.module_from_spec(spec)
spec.loader.exec_module(timings)


def at(second):
    return f"2026-12-28T01:00:{second:02}Z"


def job(name, start, end):
    return dict(name="deploy / " + name, started_at=at(start), completed_at=at(end),
                conclusion="success", steps=[])


class TimingTests(unittest.TestCase):
    def test_parallel_and_serial(self):
        run = dict(created_at=at(0), updated_at=at(50), run_attempt=1)
        jobs = [job("build", 20, 35), job("MyST drift", 5, 15), job("deploy", 40, 50)]
        result = timings.measure(run, jobs)
        self.assertEqual((result["elapsed"], result["runner"], result["gaps"], result["replay"]),
                         (50, 35, 15, 35))
        self.assertEqual(timings.measure(run, [job("A", 5, 25), job("B", 10, 20)])["gaps"], 5)

    def test_batches_and_failed_runs(self):
        def row(book, start, status):
            return dict(book=book, start=start, finish=start + 10, status=status, event="push",
                        workflow="deploy", attempt=2, elapsed=10, runner=8, gaps=2, replay=None)
        result = timings.summarize([row("A", 1, "success"), row("B", 4, "failure"),
                                    row("A", 500, "success")], 60)
        self.assertEqual(result["observed_batches"], [dict(start=1, runs=2, seconds=13, all_success=False)])
        self.assertEqual(result["summary"]["A/deploy/push"]["elapsed"]["p90"], 10)
        self.assertEqual(result["summary"]["B/deploy/batch"]["failed"], 1)

    def test_myst_concurrency(self):
        workflows = ROOT / ".github/workflows"
        pilot = yaml.safe_load((workflows / "myst-pilot.yml").read_text())
        # PyYAML reads the unquoted workflow key on as True.
        width = pilot[True]["workflow_dispatch"]["inputs"]["width"]
        self.assertEqual(width["default"], "6")
        self.assertIn("2", width["options"])
        for job in ("audit", "build"):
            self.assertEqual(pilot["jobs"][job]["strategy"]["max-parallel"], "${{ fromJSON(inputs.width) }}")
        checks = yaml.safe_load((workflows / "bindery-selfcheck.yml").read_text())
        self.assertEqual(checks["jobs"]["myst-integration"]["strategy"]["max-parallel"], 6)

    def test_pilot_is_read_only_and_pinned(self):
        pilot = yaml.safe_load((ROOT / ".github/workflows/myst-pilot.yml").read_text())
        self.assertEqual(pilot["permissions"], {"contents": "read"})
        jobs = pilot["jobs"]
        self.assertEqual(set(jobs), {"plan", "audit", "build", "verdict"})
        for name in ["audit", "build"]:
            self.assertEqual(jobs[name]["needs"], "plan")
            checkout = next(s["with"] for s in jobs[name]["steps"] if "repository" in s.get("with", {}))
            self.assertEqual(checkout["ref"], "${{ matrix.sha }}")
            self.assertFalse(checkout["persist-credentials"])
        self.assertEqual(set(jobs["verdict"]["needs"]), {"audit", "build"})
        verdict = jobs["verdict"]["steps"][0]["run"]
        for audit, build in [("failure", "success"), ("success", "failure"),
                             ("skipped", "success"), ("success", "success")]:
            script = verdict.replace("${{ needs.audit.result }}", audit).replace("${{ needs.build.result }}", build)
            result = subprocess.run(["bash", "-e", "-c", script])
            self.assertEqual(result.returncode == 0, audit == build == "success")
