"""Structural comparison of Python and JavaScript functions across MyST books."""
import ast
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import subprocess

MIN_LINES = 9
BASELINE = Path(__file__).resolve().parents[2] / "config/myst/duplicate-functions.json"


def structural(node):
    """Ignore locations and empty optional fields across Python AST versions."""
    if isinstance(node, ast.AST):
        return (type(node).__name__, tuple((key, structural(value)) for key, value in ast.iter_fields(node)
                                         if value is not None and value != []))
    if isinstance(node, list):
        return tuple(map(structural, node))
    return node


class FunctionScan:
    def __init__(self, baseline=None):
        self.baseline = json.loads(BASELINE.read_text()) if baseline is None else baseline
        self.regressions = []
        self.stale = set(self.baseline)
        self.groups = defaultdict(list)
        self.javascript = []
        self.errors = []

    def add(self, file, source):
        if file.endswith(('.js', '.cjs', '.mjs')):
            self.javascript.append((file, source))
        if not file.endswith('.py'):
            return
        try:
            tree = ast.parse(source, filename=file)
        except SyntaxError as exc:
            self.errors.append(f"Cannot parse {file}:{exc.lineno}: {exc.msg}")
            return
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if node.end_lineno - node.lineno + 1 < MIN_LINES:
                continue
            name = node.name
            node.name = ""
            if ast.get_docstring(node) is not None:
                node.body = node.body[1:]
            digest = sha256(repr(structural(node)).encode()).hexdigest()
            self.groups[digest].append((file, name, node.lineno))

    def _parse_javascript(self):
        if not self.javascript:
            return
        try:
            result = subprocess.run(
                ["node", Path(__file__).with_suffix(".mjs")],
                input=json.dumps(dict(files=self.javascript, minimum=MIN_LINES)),
                text=True, capture_output=True)
        except OSError as exc:
            self.errors.append(f"Cannot start JavaScript duplication scanner: {exc}")
            return
        if result.returncode:
            self.errors.append("JavaScript duplication scanner failed. Run npm ci in Bindery. " + result.stderr.strip())
        else:
            for digest, file, name, line in json.loads(result.stdout):
                if digest is None:
                    self.errors.append(f"Cannot parse {file}:{line}: {name}")
                else:
                    self.groups[digest].append((file, name, line))

    def findings(self):
        """Match the body and every occurrence, independently of line numbers."""
        self._parse_javascript()
        for digest, items in sorted(self.groups.items()):
            if len({file.split('/')[0] for file, _, _ in items}) < 2:
                continue
            copies = Counter(f"{file}:{name}" for file, name, _ in items)
            allowed = Counter(self.baseline.get(digest, []))
            if copies == allowed:
                self.stale.discard(digest)
            locations = ", ".join(f"{file}:{line} ({name})" for file, name, line in sorted(items))
            finding = f"Repeated function {digest[:12]}: {locations}"
            if copies - allowed:
                self.regressions.append(finding)
            yield finding
        yield from self.errors
