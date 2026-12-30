"""Deterministic Matplotlib SVG export for textbook figures."""
from pathlib import Path


def save_svg(fig, path, *, pad=0.12, dpi=None, metadata=None):
    """Write one tightly cropped SVG and release its Matplotlib resources."""
    from matplotlib import pyplot as plt

    path = Path(path)
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(
            path, format="svg", bbox_inches="tight", pad_inches=pad, dpi=dpi,
            metadata={"Date": "2026-01-01"} if metadata is None else metadata,
        )
    finally:
        plt.close(fig)
    return path


def save_illustration(fig, name, images, *, dpi=None):
    """Write a named illustration and report its path and size to the build."""
    path = save_svg(fig, images / f"{name}.svg", dpi=dpi)
    print(f"  wrote {path.relative_to(images.parent)}  ({path.stat().st_size // 1024} KB)")
    return path
