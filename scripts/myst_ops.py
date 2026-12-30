"""Run publishing tasks for one book or a selected fleet."""

import argparse, json, re, shutil, subprocess, sys, tempfile
from pathlib import Path
from myst_drift import HOME, contract, targets, load

from lib.myst_contract import commands

from lib.myst_editor import editorial

from lib.myst_generate import generate, KINDS

from publication import verify
from myst_drift import collect
from lib.myst_report import directory, record, report
import time

ACTIONS = [
    "report",
    "live",
    "generate",
    "lint",
    "fix",
    "workspace",
    "build",
    "check",
    "deploy",
    "doctor",
    "new",
    "edit",
    "preview",
]


def git(book, *args):
    return subprocess.check_output(["git", "-C", book, *args], text=True).strip()


def changed(book, base):
    files = (
        git(book, "diff", "--name-only", "-z", base, "--")
        + "\0"
        + git(book, "ls-files", "-zo", "--exclude-standard")
    )
    return sorted(set(files.split("\0")) - {""})


def run(book, cmd, a):
    if a.dry_run:
        return
    subprocess.run(cmd, cwd=book, check=True, stdout=sys.stderr if a.json else None)


def scaffold(a, template):
    name = a.book
    if not name or not re.fullmatch("[A-Za-z][A-Za-z0-9_-]+", name):
        raise ValueError("Provide a repository slug with --book")
    path = HOME / "structure/repos.json"
    catalog = load(path)
    dest = a.root / name
    if dest.exists() or any(
        r["name"].lower() == name.lower() for r in catalog["repos"]
    ):
        raise ValueError("Book already exists")
    title = a.title or name
    catalog["repos"].append(
        dict(
            name=name,
            displayName=title,
            type="book",
            isBook=True,
            lineage="original",
            source=None,
            format="myst",
            language=["Markdown"],
            description=title,
            deployedUrl=None,
            subjectTopics=[],
            build=dict(
                installCommand="npm ci",
                buildCommand="npm run build",
                outputDir="_build/html",
            ),
            status="draft",
        )
    )
    if not a.dry_run:
        with tempfile.TemporaryDirectory(dir=a.root) as tmp:
            work = Path(tmp)
            archive = work / "template.tar"
            git(a.root / template, "archive", "-o", str(archive), "HEAD")
            subprocess.run(["tar", "xf", archive, "-C", work], check=True)
            archive.unlink()
            config = work / "myst.yml"
            config.write_text(
                config.read_text()
                .replace(template, name)
                .replace("Your Book Title", json.dumps(title))
            )
            for file in ["package.json", "package-lock.json"]:
                p = work / file
                p.write_text(
                    p.read_text().replace(
                        "opiniated-mystmd-book-template", name.lower()
                    )
                )
            git(work, "init", "-b", "main")
            stage = path.with_suffix(".json.tmp")
            stage.write_text(json.dumps(catalog, indent=2, ensure_ascii=False) + "\n")
            shutil.move(str(work), dest)
            stage.replace(path)
    return dict(book=name, status="draft", path=str(dest))


def pipeline(profile, task):
    spec = commands(contract()[0], profile)[task]
    if task != "start":
        spec += " && myst-tools check-site"
    return ["node", str(HOME / "packages/myst-tools/cli.mjs"), "pipeline", task, spec]


def checks(book, profile, scripts, a):
    level = a.level
    if level == "auto":
        level = "standard"
        if a.files:
            level = "quick" if all(f.endswith(".md") for f in a.files) else "standard"
            if any(
                re.search("animation|figure|notation|h5p|audio|visual-style|css/", f)
                for f in a.files
            ):
                level = "extended"
            if any(re.search("export|typst|latex|print", f) for f in a.files):
                level = "comprehensive"
    if level == "quick":
        steps = [
            ["node_modules/.bin/myst-tools", "verify"],
            ["node_modules/.bin/myst-tools", "structure"],
        ]
    else:
        steps = [pipeline(profile, "check")]
    if level in ["extended", "comprehensive"]:
        steps.extend(
            ["npm", "run", k]
            for k in [
                "check:figures",
                "check:visuals",
                "check:interactions",
                "notation:check",
                "audio:check",
            ]
            if k in scripts
        )
        steps.append(
            [
                "node",
                str(HOME / "scripts/test-myst-layout.cjs"),
                "--book",
                book.name,
                str(book.parent),
            ]
        )
    if level in ["publication", "comprehensive"]:
        if level == "publication":
            steps = []
        steps.extend(
            ["npm", "run", k] for k in ["build:exports", "test:exports"] if k in scripts
        )
        steps.append(pipeline(profile, "deploy"))
    for step in steps:
        run(book, step, a)
    return dict(book=book.name, level=level, steps=steps, files=a.files)


def operate(book, profile, a):
    scripts = load(book / "package.json")["scripts"]
    row = dict(
        book=book.name, capabilities=profile["capabilities"], scripts=sorted(scripts)
    )
    if a.action == "live":
        url = f"https://quadriviumpress.github.io/{book.name}/"
        sha = git(book, "rev-parse", "HEAD")
        return dict(
            book=book.name,
            url=url,
            **({"expected": sha} if a.dry_run else verify(url, sha, full=a.full)),
        )
    if a.action == "generate":
        return generate(book, scripts, a, run)
    if a.action in ("lint", "fix"):
        return editorial(
            book, a, a.files or git(book, "ls-files", "-z", "--", "*.md").split("\0")
        )
    if a.action == "workspace":
        config = book / ".vscode"
        files = {
            "settings.json": {
                "[markdown]": {
                    "editor.wordWrap": "on",
                    "files.trimTrailingWhitespace": False,
                },
                "cSpell.words": load(HOME / "config/myst/editor.json")["words"],
            },
            "extensions.json": {
                "recommendations": [
                    "streetsidesoftware.code-spell-checker",
                    "yzhang.markdown-all-in-one",
                ]
            },
            "book.code-snippets": load(HOME / "config/myst/editor/book.code-snippets"),
        }
        if not a.dry_run:
            if config.is_symlink():
                raise ValueError("Symlinked editor directory")
            config.mkdir(exist_ok=True)
            for name, value in files.items():
                if not (config / name).exists():
                    with (config / name).open("x") as f:
                        json.dump(value, f, indent=2)
        return dict(book=book.name, workspace=str(config))
    if a.action == "check":
        return checks(book, profile, scripts, a)
    if a.action == "doctor":
        missing = [tool for tool in ["node", "npm", "git"] if not shutil.which(tool)]
        missing += [
            f
            for f in [
                "myst.yml",
                "package-lock.json",
                "node_modules/.bin/myst",
                "node_modules/.bin/myst-tools",
            ]
            if not (book / f).exists()
        ]
        if missing:
            row["error"] = "Missing " + ", ".join(missing)
        return row
    if a.action in ("build", "check", "deploy", "edit"):
        if a.action == "deploy":
            cmd = [
                "gh",
                "workflow",
                "run",
                "deploy.yml",
                "--repo",
                "QuadriviumPress/" + book.name,
                "--ref",
                "main",
            ]
        elif a.format != "html":
            if a.action != "build":
                raise ValueError("Use --format with build")
            script = next(
                (k for k in ["build:" + a.format, a.format] if k in scripts), None
            )
            if not script:
                raise ValueError("Unsupported export " + a.format)
            cmd = ["npm", "run", script]
        else:
            cmd = pipeline(profile, "start" if a.action == "edit" else a.action)
        run(book, cmd, a)
        return dict(book=book.name, command=cmd)
    cmd = (
        ["npm", "start"]
        if a.action == "edit"
        else [
            sys.executable,
            "-m",
            "http.server",
            str(a.port),
            "--bind",
            "127.0.0.1",
            "--directory",
            "_build/html",
        ]
    )
    if (
        a.action == "preview"
        and not a.dry_run
        and not (book / "_build/html/index.html").exists()
    ):
        raise ValueError("Build HTML first")
    run(book, cmd, a)
    return dict(book=book.name, command=cmd)


def main():
    base, profiles = contract()
    p = argparse.ArgumentParser(
        prog="quire myst",
        description=__doc__,
        epilog="For contract and migration commands use quire myst --help",
    )
    p.add_argument("action", choices=ACTIONS)
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--book")
    g.add_argument("--all", action="store_true")
    g.add_argument("--changed", action="store_true")
    p.add_argument("--base", default="HEAD")
    p.add_argument("--root", type=Path, default=HOME.parent)
    p.add_argument("--port", type=int, default=8765)
    p.add_argument("--format", choices=["html", "pdf", "docx"], default="html")
    p.add_argument(
        "--level",
        choices=[
            "auto",
            "quick",
            "standard",
            "extended",
            "publication",
            "comprehensive",
        ],
        default="auto",
    )
    p.add_argument("--kind", choices=KINDS, default="site")
    p.add_argument("--check", action="store_true")
    p.add_argument("--force", action="store_true")
    p.add_argument("--full", action="store_true")
    p.add_argument("--spell", action="store_true")
    p.add_argument("--output", type=Path)
    p.add_argument("--title")
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--json", action="store_true")
    if sys.argv[1:] == ["help"]:
        p.print_help()
        return 0
    a = p.parse_args()
    a.root = a.root.resolve()
    if a.action in ["edit", "preview", "new"] and not a.book:
        p.error("select one --book")
    rows = []
    if a.action == "new":
        rows.append(scaffold(a, base["template"]))
    else:
        known = targets(base, profiles)
        if a.book and a.book not in known:
            p.error("unknown book")
        if a.action == "report":
            audits = {
                r["book"]: r
                for r in collect(a.root / base["template"], base, known, a.book)
            }
        for name in [a.book] if a.book else profiles:
            book = a.root / name
            started = time.monotonic()
            revision = "unavailable"
            try:
                a.files = changed(book, a.base) if a.changed else None
                if a.files == []:
                    continue
                revision = git(book, "rev-parse", "HEAD")
                if a.action == "report":
                    audit = audits[name]
                    rows.append(
                        {k: audit[k] for k in ["book", "changes", "errors", "review"]}
                        | dict(revision=revision)
                    )
                else:
                    rows.append(operate(book, known[name], a))
            except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
                rows.append(dict(book=name, error=str(e)))
            if (
                not a.dry_run
                and a.action in ("check", "build", "live", "doctor", "generate", "lint")
                and "skipped" not in rows[-1]
            ):
                record(a, rows[-1], time.monotonic() - started, revision)
    if a.action == "report":
        a.output = a.output or directory(a.root)
        report(a, rows)
        if not a.json:
            print(a.output / "health.html")
    print(
        json.dumps(rows, indent=2)
        if a.json
        else "\n".join(
            r["book"] + " " + json.dumps({k: v for k, v in r.items() if k != "book"})
            for r in rows
        )
    )
    return int(any("error" in r for r in rows))


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
