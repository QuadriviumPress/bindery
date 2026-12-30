"""SVG primitives for diagrams composed from trusted drawing instructions."""


class SvgShapes:
    """Append shapes to a book's SVG, preserving its coordinate precision."""

    coordinate_format = ""

    def add(self, value):
        self.parts.append(value)

    def rect(self, x, y, w, h, *, fill, stroke, width, rx=None):
        fmt = self.coordinate_format
        radius = f' rx="{rx}"' if rx is not None else ''
        self.add(f'<rect x="{x:{fmt}}" y="{y:{fmt}}" width="{w:{fmt}}" height="{h:{fmt}}"{radius} '
                 f'fill="{fill}" stroke="{stroke}" stroke-width="{width}"/>')

    def circle(self, x, y, r, *, fill, stroke, width):
        fmt = self.coordinate_format
        self.add(f'<circle cx="{x:{fmt}}" cy="{y:{fmt}}" r="{r:{fmt}}" fill="{fill}" '
                 f'stroke="{stroke}" stroke-width="{width}"/>')

    def line(self, x1, y1, x2, y2, *, color, width, dash=None, arrow=False):
        fmt = self.coordinate_format
        extra = ' marker-end="url(#arrow)"' if arrow else ''
        if dash:
            extra += f' stroke-dasharray="{dash}"'
        self.add(f'<line x1="{x1:{fmt}}" y1="{y1:{fmt}}" x2="{x2:{fmt}}" y2="{y2:{fmt}}" '
                 f'stroke="{color}" stroke-width="{width}"{extra}/>')

    def path(self, d, *, fill, stroke, width, join=None):
        extra = f' stroke-linejoin="{join}"' if join else ''
        self.add(f'<path d="{d}" fill="{fill}" stroke="{stroke}" stroke-width="{width}"{extra}/>')
