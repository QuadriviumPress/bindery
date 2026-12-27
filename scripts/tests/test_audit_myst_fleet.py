"""Focused tests for the read-only MyST fleet inventory."""

import importlib.util
import tempfile
import unittest
from pathlib import Path


SCRIPT = Path(__file__).resolve().parents[1] / "audit-myst-fleet.py"
SPEC = importlib.util.spec_from_file_location("audit_myst_fleet", SCRIPT)
AUDIT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(AUDIT)


class AuditMystFleetTests(unittest.TestCase):
    def test_toc_excludes_binary_exports_and_deduplicates_pages(self):
        config = """project:
  toc:
    - file: index.md
    - file: chapters/ch-01.md
  exports:
    - file: exports/book.pdf
    - file: chapters/ch-01.md
"""
        self.assertEqual(AUDIT.toc_paths(config), ["index.md", "chapters/ch-01.md"])

    def test_page_reports_missing_alternative_text_with_line_numbers(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text("""# Title
```{figure} image.png
Figure caption.
```
![ ](other.png)
<img src="third.png">
```{figure} accessible.png
:alt: A useful description
```
```{figure} weak.png
:alt: Caption copied from...
```
""", encoding="utf-8")
            report = AUDIT.inspect_page(page, root)
        self.assertEqual(report["findings"], [
            {"line": 2, "kind": "figure-missing-alt"},
            {"line": 5, "kind": "image-missing-alt"},
            {"line": 6, "kind": "html-image-missing-alt"},
            {"line": 11, "kind": "figure-weak-alt"},
        ])

    def test_named_elements_and_solution_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            book = root / "sample"
            book.mkdir()
            (book / "package.json").write_text("{}")
            (book / "myst.yml").write_text("- file: a.md\n- file: b.md\n")
            (book / "a.md").write_text(r"""## Learning Goals
::::{prf:example}
::::
## 14.S: Oscillations (Summary)
```{exercise}
:label: ex:one
```
$\text{solution}$
````markdown
```{solution} literal
```
````
""")
            (book / "b.md").write_text(""":::{solution} ex:one
:class: dropdown
:::
:::{solution} missing
:class: dropdown
:::
:::{solution} ex:one
:::
""")
            report = AUDIT.inspect_book(root, "sample")
        self.assertEqual(report["element_pages"], dict.fromkeys(
            ("objectives", "examples", "exercises", "solutions", "summaries"), 1))
        self.assertEqual(report["roles"]["solution"], 3)
        self.assertEqual(report["solution_review"], [
            {"path": "b.md", "line": 4, "target": "missing", "dropdown": True, "linked": False},
            {"path": "b.md", "line": 7, "target": "ex:one", "dropdown": False, "linked": True},
        ])

    def test_truncated_and_placeholder_descriptions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text("".join(f":::{{figure}} x.png\n:alt: {alt}\n:::\n" for alt in (
                "Chapter opening illustration", "Illustration from the original text",
                "Figure 5.5 from the source textbook", "Amplitude versus…")))
            report = AUDIT.inspect_page(page, root)
        self.assertEqual([entry["line"] for entry in report["findings"]], [2, 5, 8, 11])

    def test_code_samples_do_not_create_blocking_findings(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text("""````{note}
```
![](example.png)
```
````
:::{code-block} markdown
<img src="sample.png">
:::
```{code-cell} python
print('<img src="other.png">')
```
![](real.png)
""")
            self.assertEqual(AUDIT.inspect_page(page, root)["findings"],
                             [{"line": 12, "kind": "image-missing-alt"}])


if __name__ == "__main__":
    unittest.main()
