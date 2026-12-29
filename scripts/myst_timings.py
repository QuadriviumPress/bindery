"""Read GitHub Actions timings. No workflow dispatches or repository writes."""
import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
import json
from math import ceil
from pathlib import Path
from statistics import median
import subprocess
import sys
import time


def api(book, endpoint):
    url = f"repos/QuadriviumPress/{book}/actions/{endpoint}"
    for attempt in range(3):
        try:
            return json.loads(subprocess.check_output(["gh", "api", "--cache", "10m", url]))
        except subprocess.CalledProcessError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def stamp(value):
    return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())


def duration(item):
    return stamp(item["completed_at"]) - stamp(item["started_at"])


def measure(run, jobs):
    active = sorted((j for j in jobs if j["started_at"] and j["completed_at"]
                     and j["conclusion"] != "skipped"), key=lambda j: j["started_at"])
    start = stamp(run["run_started_at"] if run["run_attempt"] > 1 else run["created_at"])
    end = start
    gaps = 0
    steps = {}
    times = {}
    for job in active:
        gaps += max(0, stamp(job["started_at"]) - end)
        end = max(end, stamp(job["completed_at"]))
        name = job["name"].split(" / ")[-1]
        times[name] = duration(job)
        for step in job["steps"]:
            if step["started_at"] and step["completed_at"] and step["conclusion"] != "skipped":
                steps[f"{name}/{step['number']} {step['name']}"] = duration(step)
    # The shared workflows save the reviewed theme only on a restore miss.
    theme = None
    for job in active:
        state = {step["name"]: step["conclusion"] for step in job["steps"]}
        if state.get("Restore reviewed MyST book theme") == "success":
            save = state.get("Save reviewed MyST book theme")
            theme = {"skipped": "hit", "success": "miss"}.get(save)
    # Optimistic replay, holding the build-to-Pages handoff constant.
    overlap = None
    if list(times) == ["MyST drift", "build", "deploy"] and len(active) == 3:
        overlap = max(times["MyST drift"], times["build"]) + times["deploy"]
        overlap += stamp(active[0]["started_at"]) - start
        overlap += stamp(active[2]["started_at"]) - stamp(active[1]["completed_at"])
    return dict(elapsed=stamp(run["updated_at"]) - start, gaps=gaps,
                runner=sum(map(duration, active)), jobs=times, steps=steps, replay=overlap, theme_cache=theme)


def collect(task):
    book, workflow, limit = task
    rows = []
    successes = 0
    for page in range(1, 11):
        runs = api(book, f"workflows/{workflow}.yml/runs?status=completed&per_page=50&page={page}")["workflow_runs"]
        for run in runs:
            event = run["display_title"] if workflow == "myst-pilot" else run["event"]
            row = dict(book=book, workflow=workflow, event=event, sha=run["head_sha"],
                       attempt=run["run_attempt"], url=run["html_url"], status=run["conclusion"],
                       start=stamp(run["created_at"]), finish=stamp(run["updated_at"]))
            rows.append(row)
            if run["conclusion"] == "success":
                jobs = api(book, f"runs/{run['id']}/attempts/{run['run_attempt']}/jobs?per_page=100")
                if jobs["total_count"] > 100:
                    raise ValueError("Incomplete jobs for " + run["html_url"])
                row.update(measure(run, jobs["jobs"]))
                successes += 1
                if successes == limit:
                    return rows
        if len(runs) < 50:
            break
    return rows


def summarize(rows, window):
    batches = []
    pushes = sorted((r for r in rows if r["event"] == "push" and r["workflow"] == "deploy"),
                    key=lambda r: r["start"])
    for row in pushes:
        if not batches or row["start"] - batches[-1][0]["start"] > window:
            batches.append([])
        batches[-1].append(row)
    spans = []
    for batch in batches:
        if len({r["book"] for r in batch}) < 2:
            continue
        for r in batch:
            r["batch"] = batch[0]["start"]
        spans.append(dict(start=batch[0]["start"], runs=len(batch),
                          seconds=max(r["finish"] for r in batch) - batch[0]["start"],
                          all_success=all(r["status"] == "success" for r in batch)))
    groups = defaultdict(list)
    for r in rows:
        kind = "batch" if "batch" in r else r["event"]
        groups[f"{r['book']}/{r['workflow']}/{kind}"].append(r)
    summary = {}
    for name, group in sorted(groups.items()):
        ok = [r for r in group if r["status"] == "success"]
        failed = sum(r["status"] == "failure" for r in group)
        stats = dict(success=len(ok), failed=failed,
                     other=len(group) - len(ok) - failed,
                     retries=sum(r["attempt"] - 1 for r in group))
        for field in ("elapsed", "runner", "gaps", "replay"):
            values = sorted(r[field] for r in ok if r[field] is not None)
            if values:
                stats[field] = dict(n=len(values), median=median(values), p90=values[ceil(.9 * len(values)) - 1])
        summary[name] = stats
    return dict(summary=summary, observed_batches=spans, runs=rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("books", nargs="*")
    parser.add_argument("--workflow", action="append", choices=["ci", "deploy", "exports", "myst-pilot"])
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--window", type=int, default=180, help="Batch window in seconds")
    args = parser.parse_args()
    catalog = Path(__file__).resolve().parents[1] / "structure/repos.json"
    books = [r["name"] for r in json.loads(catalog.read_text())["repos"]
             if r["isBook"] and r["format"] == "myst" and r["status"] == "active"]
    if args.limit < 1 or args.window < 0 or set(args.books) - set(books):
        parser.error("Check active MyST names, limit and window")
    tasks = [(b, w, args.limit) for w in args.workflow or ["ci", "deploy"]
             for b in (["bindery"] if w == "myst-pilot" else args.books or books)]
    with ThreadPoolExecutor(4) as pool:
        results = [row for group in pool.map(collect, tasks) for row in group]
    json.dump(summarize(results, args.window), sys.stdout, indent=2)
    print()
