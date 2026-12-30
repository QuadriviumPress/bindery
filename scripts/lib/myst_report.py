"""Store local run evidence separately from source checkouts."""

import hashlib
import json
from datetime import datetime, timezone
from html import escape
from pathlib import Path


def directory(root):
    return (
        Path.home()
        / ".local/state/quire"
        / hashlib.sha256(str(root).encode()).hexdigest()[:16]
    )


def record(a, row, elapsed, revision):
    path = directory(a.root) / "history.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    task = a.action
    if task == "check":
        task += " " + row.get("level", a.level)
    if task == "build":
        task += " " + a.format
    if task == "generate":
        task += " " + a.kind
    event = dict(
        book=row["book"],
        task=task,
        revision=revision,
        time=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        seconds=round(elapsed, 2),
        error=row.get("error"),
        findings=len(row.get("review", [])),
        details=row.get("review", [])[:50],
    )
    with path.open("a") as f:
        f.write(json.dumps(event) + "\n")


def report(a, rows):
    path = directory(a.root) / "history.jsonl"
    history = {}
    if path.exists():
        with path.open() as f:
            for line in f:
                event = json.loads(line)
                history.setdefault(event["book"], {}).setdefault(
                    event["task"], []
                ).append(event)
    html = [
        """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>MyST fleet health</title><style>body{font:16px system-ui;margin:4%;color:#17334a}table{border-collapse:collapse;width:100%}td,th{padding:.7em;text-align:left;border-bottom:1px solid #ccd9de}summary{cursor:pointer}strong{color:#a42b15}meter{width:2em}section{overflow:auto}</style>
<h1>MyST fleet health</h1><p>Local runs in UTC. Bars show the last ten durations relative to the slowest run of each task. Expand for details.</p><section>
<table><thead><tr><th>Book</th><th>Contract</th><th>Review</th><th>Last runs and duration</th></tr></thead><tbody>"""
    ]
    for row in rows:
        name = row["book"]
        tasks = history.get(name, {})
        row["history"] = {key: runs[-10:] for key, runs in tasks.items()}
        issues = row.get("errors", []) + row.get("changes", [])
        if issues:
            row["error"] = " | ".join(issues)
        status = (
            "<strong>" + escape(row["error"]) + "</strong>"
            if row.get("error")
            else "Passed"
        )
        html.append(
            f"<tr><th>{escape(name)}</th><td>{status}</td><td>{escape(' · '.join(row.get('review', []))) or '—'}</td><td>"
        )
        if not tasks:
            html.append("No runs recorded")
        for key, runs in sorted(row["history"].items()):
            latest = runs[-1]
            maximum = max([1] + [run["seconds"] for run in runs])
            bars = "".join(
                f'<meter min="0" max="{maximum}" value="{r["seconds"]}"></meter>'
                for r in runs
            )
            state = "<strong>Failed</strong>" if latest["error"] else "Passed"
            if latest["revision"] != row.get("revision"):
                state += " (older revision)"
            html.append(
                f"<details><summary>{escape(key)} · {state} · {latest['seconds']}s · {latest['findings']} findings · {latest['time']} {bars}</summary>"
            )
            for r in reversed(runs):
                html.append(
                    "<p>"
                    + escape(
                        f"{r['time']} {r['revision'][:10]} {r['seconds']}s {r['error'] or 'OK'}"
                    )
                    + "</p>"
                )
            for detail in latest.get("details", []):
                html.append("<p>" + escape(str(detail)) + "</p>")
            html.append("</details>")
        html.append("</td></tr>")
    html.append("</tbody></table></section></html>")
    if not a.dry_run:
        a.output.mkdir(parents=True, exist_ok=True)
        (a.output / "health.json").write_text(json.dumps(rows, indent=2) + "\n")
        (a.output / "health.html").write_text("\n".join(html))
