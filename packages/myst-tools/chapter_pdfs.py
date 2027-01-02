"""Extract complete chapter PDFs from MyST's XeLaTeX book. Managed by Bindery."""
import argparse
from bisect import bisect_right
from pathlib import Path
import re
from tempfile import TemporaryDirectory


def chapter_name(path):
    """The page's static download selects the filename shared by its sections."""
    if not re.fullmatch(r"(?:chapters/ch|experiments/exp)-\d+-.+\.md", path.as_posix()):
        return None
    with path.open(encoding="utf-8") as page:
        if page.readline().strip() != "---":
            return None
        for line in page:
            if line.strip() == "---":
                break
            match = re.fullmatch(r"- file: \.\./exports/((?:ch|exp)-[\w-]+)\.pdf", line.strip())
            if match:
                return match[1]
    return None


def ranges(articles, outline, pages):
    """Match TeX part/chapter bookmarks to the export, including non-teaching pages."""
    marks = [(name, page - 1, dest["nameddest"].split(".")[0])
             for _, name, page, dest in outline
             if re.match(r"^(chapter\*?|part)\.", dest.get("nameddest", ""))]
    if len(marks) != len(articles):
        raise ValueError(f"PDF has {len(marks)} article bookmarks, expected {len(articles)}")
    groups = {}
    starts = {}
    for i, (article, (title, start, kind)) in enumerate(zip(articles, marks)):
        end = marks[i + 1][1] if i + 1 < len(marks) else pages
        if not 2 <= start < end <= pages or (kind == "part") != ("file" not in article):
            raise ValueError(f"Unexpected print boundary at {title}")
        if kind == "part":
            continue
        path = Path(article["file"])
        # MyST truncates generated page slugs to 50 characters.
        starts[start] = path.stem.lower()[:50].rstrip("-")
        key = chapter_name(path)
        if not key:
            continue
        if key in groups:
            if groups[key][2] != start:
                raise ValueError(f"Non-contiguous sections for {key}")
            title, start, _ = groups[key]
        groups[key] = title, start, end
    if not groups:
        raise ValueError("No chapter files in this PDF export")
    return groups, starts


def extract(book, path, title, start, end, starts, site, outline):
    import pymupdf as pdf
    with pdf.open() as out:
        out.insert_pdf(book, from_page=start, to_page=end - 1, links=False)
        # Keep the original attribution and license, including their links.
        out.insert_pdf(book, from_page=1, to_page=1)
        out.set_metadata({"title": title, "author": book.metadata["author"]})
        toc = [[1, title, 1]]
        for _, label, page, dest in outline:
            if start <= page - 1 < end and not dest.get("nameddest", "").startswith("chapter"):
                toc.append([2, label, page - start])
        toc.append([1, "Source and license", len(out)])
        out.set_toc(toc)
        boundaries = sorted(starts)
        for n in range(start, end):
            page = out[n - start]
            for link in book[n].get_links():
                target = link.get("page", -1)
                if link["kind"] == pdf.LINK_URI:
                    page.insert_link(link)
                elif start <= target < end:
                    point = link.get("to", pdf.Point())
                    if link["kind"] == pdf.LINK_NAMED:
                        point = point * book[target].transformation_matrix
                    page.insert_link({"kind": pdf.LINK_GOTO, "page": target - start,
                                      "to": point, "from": link["from"]})
                elif target >= 0:
                    idx = bisect_right(boundaries, target)
                    url = site + (starts[boundaries[idx - 1]] + "/" if idx else "")
                    page.insert_link({"kind": pdf.LINK_URI, "uri": url, "from": link["from"]})
        out.save(path, garbage=4, deflate=True)
    with pdf.open(path) as check:
        if check.is_repaired or len(check) != end - start + 1:
            raise ValueError(f"Invalid chapter PDF: {path}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--if-available", action="store_true", help="Skip absent or older, incompatible exports")
    args = parser.parse_args()
    if args.if_available and not any(Path("exports").glob("*.pdf")):
        return
    import pymupdf as pdf
    import yaml
    project = yaml.safe_load(Path("myst.yml").read_text())["project"]
    spec = next(x for x in project["exports"] if x["format"] == "pdf+tex")
    source = Path(spec["output"])
    if args.if_available and not source.exists():
        return
    site = "https://quadriviumpress.com/" + project["github"].split("/")[-1] + "/"
    with pdf.open(source) as book:
        outline = book.get_toc(simple=False)
        try:
            groups, starts = ranges(spec["articles"], outline, len(book))
        except ValueError as error:
            if not args.if_available:
                raise
            print(f"::warning::Skipping incompatible chapter downloads. {error}")
            return
        with TemporaryDirectory(dir=source.parent) as tmp:
            for name, (title, start, end) in groups.items():
                extract(book, Path(tmp) / (name + ".pdf"), title, start, end, starts, site, outline)
            for path in Path(tmp).glob("*.pdf"):
                path.replace(source.parent / path.name)
        print(f"Extracted {len(groups)} chapter PDFs from {source}")


if __name__ == "__main__":
    main()
