"""PDF text fragments and artwork geometry for block-based extraction."""
from __future__ import annotations

from dataclasses import dataclass
from typing import ClassVar

from mathtext import FLAT_FONTS, font_class


@dataclass
class Char:
    c: str
    x: float
    y: float          # baseline origin
    size: float
    font: str
    color: int = 0
    w: float = 0.0    # advance width, used to spot missing inter-word spaces


@dataclass
class Fragment:
    body_size: ClassVar[float]
    chars: list
    bbox: tuple
    column: str

    @property
    def baseline(self):
        """Baseline of the full-size text, ignoring scripts and delimiters."""
        vis = [c for c in self.chars if c.c.strip() and c.font not in FLAT_FONTS]
        if not vis:
            vis = [c for c in self.chars if c.c.strip()]
        if not vis:
            return round(self.chars[0].y, 1)
        top = max(c.size for c in vis)
        counts = {}
        for ch in vis:
            if ch.size >= top - 0.7:
                counts[round(ch.y, 1)] = counts.get(round(ch.y, 1), 0) + 1
        return max(counts.items(), key=lambda kv: kv[1])[0]

    @property
    def is_delimiter(self):
        return all(c.font in FLAT_FONTS for c in self.chars if c.c.strip())

    @property
    def size(self):
        vis = [round(c.size, 1) for c in self.chars if c.c.strip()]
        if not vis:
            return self.body_size
        counts = {}
        for v in vis:
            counts[v] = counts.get(v, 0) + 1
        return max(counts.items(), key=lambda kv: (kv[1], v))[0]

    @property
    def maxsize(self):
        vis = [c.size for c in self.chars if c.c.strip()]
        return max(vis) if vis else self.body_size

    @property
    def raw(self):
        return "".join(c.c for c in self.chars)

    @property
    def fonts(self):
        return {c.font for c in self.chars if c.c.strip()}


def _inflate(r, d):
    return (r[0] - d, r[1] - d, r[2] + d, r[3] + d)


def _overlap(a, b):
    return not (a[2] < b[0] or b[2] < a[0] or a[3] < b[1] or b[3] < a[1])


def _union(a, b):
    return (min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3]))


#: fills used by the margin's information and caution symbols
ICON_FILLS = {(0.93, 0.11, 0.14), (0.08, 0.46, 0.74), (0.34, 0.69, 0.89),
              (0.18, 0.19, 0.57), (0.73, 0.73, 1.0)}


def artwork_clusters(page, boxes, pad=9, frags=(), *, header_y, footer_y):
    """Cluster the page's vector drawings and images into figure candidates."""
    box_rects = [r for _, r in boxes]
    text_rects = [f.bbox for f in frags
                  if any(font_class(c.font) == "text" for c in f.chars if c.c.strip())]
    rects = []
    for dr in page.get_drawings():
        r = dr["rect"]
        if r.is_empty or r.is_infinite:
            continue
        rect = (r.x0, r.y0, r.x1, r.y1)
        if rect[3] < header_y + 4 or rect[1] > footer_y:
            continue
        if rect[2] - rect[0] > 520 and rect[3] - rect[1] > 620:
            continue
        # box backgrounds, their title strips and their rules are not artwork
        if any(rect[0] >= b[0] - 2 and rect[2] <= b[2] + 2
               and rect[1] >= b[1] - 2 and rect[3] <= b[3] + 2 for b in box_rects):
            continue
        stroke = dr.get("color")
        if stroke is not None and tuple(round(v, 2) for v in stroke) == (0.8, 0.76, 0.48):
            continue                     # the bracket linking a margin call-out
        if rect[2] - rect[0] <= 17 and rect[3] - rect[1] <= 17:
            fill = dr.get("fill")
            if fill is not None and tuple(round(v, 2) for v in fill) in ICON_FILLS:
                continue                 # a margin information/caution symbol
        # hyperlink and glossary underlines are drawings too
        if rect[3] - rect[1] <= 3.0 and any(
                rect[0] >= t[0] - 3 and rect[2] <= t[2] + 3
                and rect[1] >= t[1] - 3 and rect[3] <= t[3] + 4 for t in text_rects):
            continue
        rects.append(rect)
    for block in page.get_text("dict")["blocks"]:
        if block["type"] == 1:
            rects.append(tuple(block["bbox"]))
    # union-find style agglomeration
    clusters = []
    for rect in rects:
        hit = [c for c in clusters if _overlap(_inflate(rect, pad), _inflate(c, pad))]
        for c in hit:
            clusters.remove(c)
            rect = _union(rect, c)
        clusters.append(rect)
    changed = True
    while changed:
        changed = False
        for i in range(len(clusters)):
            for j in range(i + 1, len(clusters)):
                if _overlap(_inflate(clusters[i], pad), _inflate(clusters[j], pad)):
                    clusters[i] = _union(clusters[i], clusters[j])
                    del clusters[j]
                    changed = True
                    break
            if changed:
                break
    return clusters


def attach_figure_text(clusters, frags, pad=9):
    """Grow clusters over the text that belongs to the artwork."""
    out = list(clusters)
    changed = True
    while changed:
        changed = False
        for f in frags:
            if all(font_class(c.font) != "figure" for c in f.chars if c.c.strip()):
                continue
            for i, c in enumerate(out):
                if _overlap(_inflate(f.bbox, pad + 3), _inflate(c, pad + 3)):
                    new = _union(c, f.bbox)
                    if new != c:
                        out[i] = new
                        changed = True
                    break
            else:
                out.append(f.bbox)
                changed = True
    # merge again after growth
    changed = True
    while changed:
        changed = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                if _overlap(_inflate(out[i], pad - 3), _inflate(out[j], pad - 3)):
                    out[i] = _union(out[i], out[j])
                    del out[j]
                    changed = True
                    break
            if changed:
                break
    return [c for c in out if (c[2] - c[0]) * (c[3] - c[1]) > 400]
