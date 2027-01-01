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

    def test_quick_reviews_ignore_literal_examples_and_other_dropdowns(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text("""```{admonition} Why?
:class: qp-review dropdown
Answer
```
```{tip} As you read
:class: qp-chapter
Try it.
```
```{admonition} Predict?
:class: qp-chapter dropdown qp-review
Answer
```
```{admonition} Other
:class: dropdown
```
````markdown
```{admonition} Example
:class: dropdown qp-review
```
````
""")
            report = AUDIT.inspect_page(page, root)
            for key in ("quick_reviews", "chapter_checks", "guided_tasks"):
                self.assertEqual(report[key], 1)

    def test_imported_activities(self):
        for line, expected in [
            ("::::{admonition} Chapter Checklist", "objectives"),
            ("## 3.4 Check Your Understanding", "exercises"),
            ("**Test Yourself**", "exercises"),
            ("> **Practice**", "exercises"),
            ("> > **Solution**", "solutions"),
            ("> **Example**", "examples"),
            ("## Practice in music", None),
            ("> **Solution** is a word.", None),
        ]:
            with self.subTest(line=line):
                self.assertEqual(AUDIT.named_element(line, AUDIT.DIRECTIVE.match(line)), expected)

    def test_review_candidates_only_lists_unmatched_teaching_pages(self):
        pages = [{"path": path, "elements": []} for path in
                 ("index.md", "front/credits.md", "content/a.myst", "chapters/b.ipynb", "experiments/c.md")]
        pages.append({"path": "chapters/d.md", "elements": ["examples"]})
        books = [{"book": "sample", "pages": pages}]
        self.assertEqual(list(AUDIT.review_candidates(books, "examples")),
                         ["sample/content/a.myst", "sample/experiments/c.md"])

    def test_truncated_and_placeholder_descriptions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text("".join(f":::{{figure}} x.png\n:alt: {alt}\n:::\n" for alt in (
                "Chapter opening illustration", "Illustration from the original text",
                "Figure 5.5 from the source textbook", "Amplitude versus…")))
            report = AUDIT.inspect_page(page, root)
        self.assertEqual([entry["line"] for entry in report["findings"]], [2, 5, 8, 11])

    def test_inline_placeholders_and_raw_markup_need_review(self):
        for alt in ("Figure", "Plot of $\\theta_{1}$", "Forces in [Figure 3.3](#fig-3-3)", "Mode A^{1}",
                    "Figure 14.6", "Fig. 3", "Two engines, each with $980 hp$", "No heat transfer $(Q = 0)$",
                    "A chart from [the agency](https://example.org/chart)", "Photo: http://example.org/1",
                    "Wakes at sea.<sup>1</sup>"):
            self.assertTrue(AUDIT.weak_alt(alt), alt)
        for alt in ("Two blocks joined by a spring", "Items cost $2 or $3 each", "Prices of $2-$3 a unit",
                    "Figure 14.6 shows two blocks", "Region where x < a and b > c", "Region x<w and y>c",
                    "Ions of [Fe(CN)₆](aq)", "Plot of [A](t)", "Angle θ₁ versus θ"):
            self.assertFalse(AUDIT.weak_alt(alt), alt)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text("Text\n\n![Figure](a.png)\n![See [the chart](#c)](b.png)\n"
                            '<img src="c.png" alt="Figure 2">\n<img src="d.png" alt="">\n')
            self.assertEqual(AUDIT.inspect_page(page, root)["findings"],
                             [{"line": 3, "kind": "image-weak-alt"},
                              {"line": 4, "kind": "image-weak-alt"},
                              {"line": 5, "kind": "image-weak-alt"}])

    def test_captions_split_from_a_sentence_need_review(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            page = root / "index.md"
            page.write_text(""":::{figure} a.png
:label: fig-1
:alt: A thin lens

outgoing rays diverge is called a virtual image.
:::
:::{figure} b.png
:alt: A thick lens

A lens with two curved sides.
:::
""")
            self.assertEqual(AUDIT.inspect_page(page, root)["findings"],
                             [{"line": 1, "kind": "figure-caption-fragment"}])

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
