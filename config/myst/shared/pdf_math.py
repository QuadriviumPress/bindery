"""PDF glyph runs to Markdown. Each edition supplies its font and equation rules."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from math_glyphs import math_alnum_to_latex


def char_to_latex(ch: str, symbols) -> str:
    """Translate one character into math-mode LaTeX."""
    if len(ch) != 1:
        return ch
    m = math_alnum_to_latex(ch)
    if m is not None:
        return m
    if ch in symbols:
        return symbols[ch]
    if ch in "%$#&_":
        return "\\" + ch
    if ch == "\u00a0":
        return "~"
    return ch


_LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl",
              "\ufb03": "ffi", "\ufb04": "ffl"}


def char_to_text(ch: str) -> str:
    """Translate one character into Markdown body text."""
    if len(ch) > 1:
        return ch                       # a synthetic, already-formatted run
    if ch in _LIGATURES:
        return _LIGATURES[ch]
    if ch == "\u0001BULLET\u0001":
        return ch
    if ch in "$*_`<>\\":
        return "\\" + ch
    if ch == "\u00a4":
        return ""
    return ch


#: unit symbols that may legitimately carry a raised digit, so that ``m2``
#: reads as an exponent while ``sentences5`` reads as a sidenote marker
UNIT_TOKENS = {
    "m", "km", "cm", "mm", "nm", "pm", "s", "ms", "ns", "yr", "hr", "ft", "mi",
    "W", "kW", "MW", "GW", "TW", "mW", "J", "kJ", "MJ", "GJ", "TJ", "EJ",
    "kg", "g", "mg", "L", "mL", "N", "Pa", "K", "V", "A", "Hz", "mol",
    "Wh", "kWh", "MWh", "GWh", "TWh", "cal", "Btu", "AU", "ly", "Mt", "Gt",
    "px", "bbl", "R", "M", "T", "C", "E", "P", "Q", "d",
}

MATH_WORDS = {"ln", "log", "exp", "sin", "cos", "tan", "max", "min", "arctan"}
_NEUTRAL_CHARS = set("0123456789.,()[]{}/+-=<>%|'")
_TAIL_PUNCT = set(",.;:!?")


def _modal(values):
    counts = {}
    for v in values:
        counts[v] = counts.get(v, 0) + 1
    return max(counts.items(), key=lambda kv: kv[1])[0]


MONO_MARK = "\u0002"


def _token_before(atoms, k):
    """The alphabetic token ending just before index ``k``, at its own level."""
    if k <= 0:
        return ""
    level = atoms[k - 1][1]
    j = k - 1
    letters = []
    while j >= 0:
        ch, path, _ = atoms[j]
        if path != level or not ch.c.strip() or not ch.c.isalpha():
            break
        letters.append(ch.c)
        j -= 1
    return "".join(reversed(letters))


@dataclass(frozen=True)
class LineRenderer:
    """Classify mixed prose and math, then emit each run with the book's renderer."""

    font_class: Callable
    is_mathchar: Callable
    script_levels: Callable
    style_of: Callable
    emit_math: Callable
    merge_marks: Callable | None = None

    def strip_icons(self, chars):
        """Remove margin symbols, reporting which ones were present."""
        kinds = []
        kept = []
        body = [c for c in chars if c.c.strip() and self.font_class(c.font) not in ("icon",)]
        base_size = max((c.size for c in body), default=9.8)
        base_y = body[0].y if body else 0.0
        for ch in chars:
            if self.font_class(ch.font) == "icon":
                kinds.append({"i": "info", "\u25a0": "change",
                              "\u25b6": "bullet", "\u2713": "check"}.get(ch.c, "info"))
                glyph = {"\u25b6": "\u0001BULLET\u0001", "i": "\u24d8", "\u2713": "\u2713"}
                if ch.c in glyph:
                    kept.append(type(ch)(glyph[ch.c], ch.x, base_y, base_size,
                                         "TeXGyrePagellaX-Regular", 0, ch.w))
                continue
            kept.append(ch)
        while kept and not kept[0].c.strip():
            kept.pop(0)
        return kept, kinds

    def insert_spaces(self, chars):
        """Re-introduce word spaces that pdfTeX expressed purely as kerning."""
        out = []
        for ch in chars:
            if out and ch.c.strip() and out[-1].c.strip() \
                    and not (self.font_class(ch.font) == "mono" and self.font_class(out[-1].font) == "mono"):
                prev = out[-1]
                gap = ch.x - (prev.x + (prev.w or 0.0))
                if gap > 0.22 * max(prev.size, ch.size):
                    spacer = type(ch)(" ", prev.x + (prev.w or 0.0), prev.y,
                                      prev.size, prev.font)
                    out.append(spacer)
            out.append(ch)
        return out

    def render_math_only(self, chars):
        """Emit one known math run without classifying it as prose."""
        chars, _ = self.strip_icons(chars)
        if not chars:
            return ""
        levelled = self.script_levels(self.insert_spaces(chars))
        return self.emit_math([[ch, path, ""] for ch, path in levelled])

    def render_line(self, chars, *, allow_math=True, sidenotes=True, italics=True, math_renderer=None):
        """Render one merged logical line into Markdown."""
        chars, _ = self.strip_icons(chars)
        if not chars:
            return ""
        chars = self.insert_spaces(chars)
        levelled = self.script_levels(chars)
        atoms = [[ch, path, ""] for ch, path in levelled]
        if self.merge_marks:
            atoms = self.merge_marks(atoms)
        n = len(atoms)
        if n == 0:
            return ""

        core = [False] * n
        for k, (ch, path, _) in enumerate(atoms):
            if ch.c.strip() and self.is_mathchar(ch):
                core[k] = True

        # -- sidenote markers ---------------------------------------------------
        marks = [False] * n
        if sidenotes:
            k = 0
            while k < n:
                ch, path, _ = atoms[k]
                if path == ("^",) and ch.c.isdigit() and not self.is_mathchar(ch):
                    j = k
                    while j + 1 < n and atoms[j + 1][1] == ("^",) \
                            and atoms[j + 1][0].c.isdigit() and not self.is_mathchar(atoms[j + 1][0]):
                        j += 1
                    prev = None
                    p = k - 1
                    while p >= 0 and not atoms[p][0].c.strip():
                        p -= 1
                    if p >= 0:
                        prev = atoms[p][0]
                    nxt = None
                    q = j + 1
                    while q < n and not atoms[q][0].c.strip():
                        q += 1
                    if q < n:
                        nxt = atoms[q][0]
                    exponent = False
                    if prev is not None:
                        if self.is_mathchar(prev) or prev.c.isdigit() or prev.c in ")]":
                            exponent = True
                        elif prev.c.isalpha() and _token_before(atoms, p + 1) in (
                                UNIT_TOKENS | MATH_WORDS):
                            exponent = True
                    # an isotope label: raised digits welded to the element symbol
                    if nxt is not None and not exponent and q == j + 1 \
                            and (nxt.c.isupper() or atoms[q][1]):
                        exponent = True
                    if nxt is not None and self.is_mathchar(nxt) and not exponent:
                        if prev is not None and (prev.c.isdigit() or prev.c.isalpha()):
                            exponent = True
                    if not exponent:
                        for t in range(k, j + 1):
                            marks[t] = True
                    k = j + 1
                else:
                    k += 1

        # -- ordinals (64th, 1st) are prose, not exponents ---------------------
        ordinal = [False] * n
        k = 0
        while k < n:
            ch, path, _ = atoms[k]
            if path == ("^",) and ch.c.isalpha() and self.font_class(ch.font) == "text":
                j = k
                while j + 1 < n and atoms[j + 1][1] == ("^",) and atoms[j + 1][0].c.isalpha():
                    j += 1
                word = "".join(atoms[t][0].c for t in range(k, j + 1)).lower()
                p = k - 1
                while p >= 0 and not atoms[p][0].c.strip():
                    p -= 1
                if word in ("st", "nd", "rd", "th") and p >= 0 and not atoms[p][1]:
                    for t in range(k, j + 1):
                        ordinal[t] = True
                k = j + 1
            else:
                k += 1

        # -- scripts belong to the mathematics ---------------------------------
        for k, (ch, path, _) in enumerate(atoms):
            if path and ch.c.strip() and not marks[k] and not ordinal[k]:
                core[k] = True

        ismath = list(core) if allow_math else [False] * n
        if allow_math:
            self._absorb(atoms, ismath, marks)

        return self._emit(atoms, ismath, marks, italics=italics, math_renderer=math_renderer)

    def _absorb(self, atoms, ismath, marks):
        for _ in range(4):
            before = list(ismath)
            self._absorb_once(atoms, ismath, marks)
            if ismath == before:
                break
        self._drop_empty_runs(atoms, ismath)

    def _absorb_once(self, atoms, ismath, marks):
        n = len(atoms)

        def visible(k):
            return atoms[k][0].c.strip() != ""

        # neutral characters directly attached to mathematics
        changed = True
        while changed:
            changed = False
            for k in range(n):
                if ismath[k] or marks[k] or not visible(k):
                    continue
                c = atoms[k][0].c
                if c not in _NEUTRAL_CHARS:
                    continue
                left = k > 0 and ismath[k - 1] and visible(k - 1)
                right = k + 1 < n and ismath[k + 1] and visible(k + 1)
                if not (left or right):
                    continue
                if c in _TAIL_PUNCT and not (left and right):
                    nxt = atoms[k + 1][0].c if k + 1 < n else ""
                    prv = atoms[k - 1][0].c if k else ""
                    grouped = c in ".," and prv.isdigit() and nxt.isdigit()
                    if not (grouped and (left or right)):
                        continue
                ismath[k] = True
                changed = True

        # short unit-like words welded to a maths run with no intervening space
        k = 0
        while k < n:
            ch, path, _ = atoms[k]
            if path or not ch.c.isalpha() or ismath[k] or self.font_class(ch.font) == "mono":
                k += 1
                continue
            j = k
            while j + 1 < n and atoms[j + 1][0].c.isalpha() and not atoms[j + 1][1]:
                j += 1
            token = "".join(atoms[t][0].c for t in range(k, j + 1))
            touch_left = k > 0 and ismath[k - 1] and visible(k - 1)
            touch_right = j + 1 < n and ismath[j + 1] and visible(j + 1)
            if token in MATH_WORDS:
                near_left = k > 0 and ismath[k - 1] and (visible(k - 1) or (k > 1 and ismath[k - 2]))
                near_right = j + 1 < n and (ismath[j + 1] or (j + 2 < n and not visible(j + 1) and ismath[j + 2]))
                touch_left, touch_right = touch_left or near_left, touch_right or near_right
            if (touch_left or touch_right) and (token in UNIT_TOKENS or token in MATH_WORDS):
                for t in range(k, j + 1):
                    ismath[t] = True
            k = j + 1

        # bridge two maths runs separated only by digits, spaces and operators
        for k in range(n):
            if not ismath[k]:
                continue
            j = k + 1
            buf = []
            while j < n and not ismath[j] and not marks[j]:
                c = atoms[j][0].c
                if len(c) != 1 or c.isalpha() or c in ";:":
                    break
                buf.append(j)
                j += 1
            if j < n and ismath[j] and buf and len(buf) <= 7:
                for b in buf:
                    ismath[b] = True

        # a trailing operator invites the number that follows it
        _OPS = set("=+-<>/") | {"\u00d7", "\u2212", "\u2248", "\u223c", "\u2264", "\u2265",
                                "\u00b7", "\u2261", "\u221d", "\u00f7"}
        for k in range(n):
            if not ismath[k]:
                continue
            if k + 1 < n and ismath[k + 1]:
                continue
            if atoms[k][0].c not in _OPS:
                continue
            j = k + 1
            if j < n and not visible(j):
                j += 1
            start = j
            while j < n and (atoms[j][0].c.isdigit() or atoms[j][0].c in ".,"):
                j += 1
            while j > start and atoms[j - 1][0].c in ".,":
                j -= 1
            if j > start and (j >= n or not atoms[j][0].c.isalpha()):
                for t in range(k + 1, j):
                    ismath[t] = True

    def _drop_empty_runs(self, atoms, ismath):
        """A run with no genuine mathematics in it is prose after all."""
        n = len(atoms)
        k = 0
        while k < n:
            if ismath[k]:
                j = k
                while j + 1 < n and ismath[j + 1]:
                    j += 1
                has_math = any(atoms[t][0].c.strip() and
                               (self.is_mathchar(atoms[t][0]) or atoms[t][1])
                               for t in range(k, j + 1))
                visible_any = any(atoms[t][0].c.strip() for t in range(k, j + 1))
                if not has_math or not visible_any:
                    for t in range(k, j + 1):
                        ismath[t] = False
                k = j + 1
            else:
                k += 1

    def _emit(self, atoms, ismath, marks, italics=True, math_renderer=None):
        n = len(atoms)
        pieces = []          # (kind, payload) with kind in {"t","m","f"}
        k = 0
        while k < n:
            if ismath[k]:
                j = k
                while j + 1 < n and ismath[j + 1]:
                    j += 1
                while j > k and not atoms[j][0].c.strip():
                    j -= 1
                while k < j and not atoms[k][0].c.strip():
                    pieces.append(("t", " ", ""))
                    k += 1
                if math_renderer:
                    pieces.append(("rendered", math_renderer([a[0] for a in atoms[k:j + 1]]), ""))
                else:
                    pieces.append(("m", self.emit_math(atoms[k:j + 1]), ""))
                k = j + 1
            elif marks[k]:
                j = k
                digits = ""
                while j < n and marks[j]:
                    digits += atoms[j][0].c
                    j += 1
                pieces.append(("f", digits, ""))
                k = j
            elif self.font_class(atoms[k][0].font) == "mono":
                j = k
                run = ""
                while j < n and (self.font_class(atoms[j][0].font) == "mono"
                                 or (not atoms[j][0].c.strip() and j + 1 < n
                                     and self.font_class(atoms[j + 1][0].font) == "mono")):
                    run += atoms[j][0].c
                    j += 1
                pieces.append(("u", run, ""))
                k = j
            else:
                ch = atoms[k][0]
                style = self.style_of(ch) if ch.c.strip() else None
                if style and not italics:
                    style = "**" if "**" in style else ""
                pieces.append(("t", char_to_text(ch.c), style))
                k += 1

        # coalesce text with identical styling, ignoring the style of spaces
        out = []
        cur_style = ""
        buf = []

        def flush():
            nonlocal buf, cur_style
            if not buf:
                return
            text = "".join(buf)
            if cur_style and text.strip():
                lead = len(text) - len(text.lstrip())
                trail = len(text) - len(text.rstrip())
                out.append(text[:lead] + cur_style + text[lead:len(text) - trail]
                           + cur_style + (text[len(text) - trail:] if trail else ""))
            else:
                out.append(text)
            buf = []

        for kind, payload, style in pieces:
            if kind == "t":
                if style is None or style == cur_style:
                    buf.append(payload)
                else:
                    flush()
                    cur_style = style
                    buf.append(payload)
            else:
                flush()
                cur_style = ""
                if kind == "m":
                    out.append("$" + payload + "$")
                elif kind == "rendered":
                    out.append(payload)
                elif kind == "u":
                    out.append(MONO_MARK + payload + MONO_MARK)
                else:
                    out.append(f"[^{payload}]")
        flush()
        return "".join(out)
