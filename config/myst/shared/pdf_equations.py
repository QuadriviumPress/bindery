"""Script levels and stacked equations for the two block-based PDF importers."""
from __future__ import annotations

from pdf_math import _modal


def script_levels(chars, flat_fonts):
    """Assign a script-nesting path to every character from its geometry."""
    vis = [c for c in chars if c.c.strip() and c.font not in flat_fonts]
    if not vis:
        vis = [c for c in chars if c.c.strip()]
    if not vis:
        return [(c, ()) for c in chars]
    base_y = _modal([round(c.y, 1) for c in vis])
    base_size = max(round(c.size, 1) for c in vis
                    if abs(round(c.y, 1) - base_y) <= 0.7) if any(
        abs(round(c.y, 1) - base_y) <= 0.7 for c in vis) else max(
        round(c.size, 1) for c in vis)
    stack = [(base_y, base_size, None)]
    out = []
    for ch in chars:
        if ch.font in flat_fonts and ch.c.strip():
            # an extensible delimiter closes any script it encloses
            del stack[1:]
            out.append((ch, ()))
            continue
        if not ch.c.strip():
            out.append((ch, tuple(s[2] for s in stack[1:])))
            continue
        y, sz = round(ch.y, 1), round(ch.size, 1)
        while len(stack) > 1:
            top = stack[-1]
            if abs(y - top[0]) <= 0.8 and abs(sz - top[1]) <= 0.6:
                break
            if sz <= top[1] - 0.45 and abs(y - top[0]) > 0.55:
                break                       # a deeper script; keep the stack
            stack.pop()
        top = stack[-1]
        if abs(y - top[0]) <= 0.8 and abs(sz - top[1]) <= 0.6:
            pass
        elif sz <= top[1] - 0.45 and abs(y - top[0]) > 0.55:
            stack.append((y, sz, "^" if y < top[0] - 0.4 else "_"))
        else:
            # a plain change of size on the same baseline is a font change
            stack = [(y, sz, None)]
        out.append((ch, tuple(s[2] for s in stack[1:])))
    return out


def render_fraction_region(chars, bars, render_math_only, tidy_math):
    """Rebuild ``\\frac`` structures that pdfTeX drew as stacked rows and a rule.

    ``bars`` are the fraction rules as ``(x0, y, x1)``; the widest one is the
    outermost fraction, and everything to its left and right, and above and
    below it, is laid out recursively.
    """
    def render(chars, bars):
        chars = [c for c in chars if c.c.strip()]
        if not chars:
            return ""
        bars = sorted(bars, key=lambda b: -(b[2] - b[0]))
        if not bars:
            return render_math_only(chars)
        bar = bars[0]
        rest = bars[1:]
        lo, hi = bar[0] - 1.0, bar[2] + 1.0
        kind = bar[3] if len(bar) > 3 else "frac"

        def mid(c):
            return c.x + (c.w or 0.0) / 2.0

        left = [c for c in chars if mid(c) < lo]
        right = [c for c in chars if mid(c) > hi]
        over = [c for c in chars if lo <= mid(c) <= hi and c.y < bar[1]]
        under = [c for c in chars if lo <= mid(c) <= hi and c.y > bar[1]]

        def pick(pred):
            return [b for b in rest if pred(b)]

        out = []
        if kind == "sqrt":
            left = [c for c in left
                    if not (c.c == "\u221a" and abs(c.x + (c.w or 0.0) - bar[0]) < 4)]
            under = under + over
        if left:
            out.append(render(left, pick(lambda b: b[2] <= lo)))
        num = render(over, pick(lambda b: b[0] >= lo and b[2] <= hi and b[1] < bar[1]))
        den = render(under, pick(lambda b: b[0] >= lo and b[2] <= hi and b[1] > bar[1]))
        if kind == "sqrt":
            out.append("\\sqrt{" + den + "}")
        else:
            out.append("\\frac{" + num + "}{" + den + "}")
        if right:
            out.append(render(right, pick(lambda b: b[0] >= hi)))
        return tidy_math(" ".join(p for p in out if p))

    return render(chars, bars)
