"""Generate BirdBuddy PNG application icons from vector-style primitives.

Requires Pillow (``python -m pip install Pillow``). Run from the project root:

    python scripts/generate_icons.py

Produces standard and maskable 192/512 px icons plus a 180 px Apple touch icon
in ``static/img/``. Supersampling keeps edges smooth at launcher sizes.
"""

from __future__ import annotations

import sys
from pathlib import Path

try:
    from PIL import Image, ImageDraw
except ImportError:
    sys.exit("Pillow is required: python -m pip install Pillow")

IMG_DIR = Path(__file__).resolve().parents[1] / "static" / "img"

GREEN = (47, 111, 94, 255)       # #2f6f5e
GREEN_DARK = (34, 88, 73, 255)   # wing accent
CREAM = (244, 247, 243, 255)     # #f4f7f3
GOLD = (230, 190, 53, 255)       # beak


def make_icon(size: int, *, maskable: bool = False) -> Image.Image:
    """Render a BirdBuddy icon at ``size`` px (4x supersampled)."""
    ss = 4
    s = size * ss
    image = Image.new("RGBA", (s, s), GREEN)
    draw = ImageDraw.Draw(image)

    # Maskable icons keep all artwork inside the central safe zone (Android
    # adaptive icon masks can crop up to ~20% around the edges).
    inset = 0.14 if maskable else 0.08
    box = (s * inset, s * inset, s * (1 - inset), s * (1 - inset))
    span_x = box[2] - box[0]
    span_y = box[3] - box[1]

    def pt(x: float, y: float) -> tuple[float, float]:
        return (box[0] + (x / 100) * span_x, box[1] + (y / 100) * span_y)

    def ellipse(x0: float, y0: float, x1: float, y1: float, fill: tuple) -> None:
        draw.ellipse([pt(x0, y0), pt(x1, y1)], fill=fill)

    def polygon(points: list[tuple[float, float]], fill: tuple) -> None:
        draw.polygon([pt(x, y) for x, y in points], fill=fill)

    # Tail feathers (pointing down-left)
    polygon([(30, 54), (7, 74), (22, 76), (40, 66)], CREAM)
    polygon([(27, 60), (12, 82), (31, 74), (42, 64)], CREAM)

    # Body and head form one bold silhouette
    ellipse(24, 40, 76, 80, CREAM)
    ellipse(48, 18, 82, 52, CREAM)

    # Folded wing accent
    ellipse(30, 48, 66, 74, GREEN_DARK)

    # Beak and eye
    polygon([(79, 31), (97, 27), (81, 39)], GOLD)
    ellipse(68, 27, 73, 32, GREEN)

    return image.resize((size, size), Image.Resampling.LANCZOS)


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    outputs = {
        "icon-192.png": make_icon(192),
        "icon-512.png": make_icon(512),
        "icon-maskable-192.png": make_icon(192, maskable=True),
        "icon-maskable-512.png": make_icon(512, maskable=True),
        "apple-touch-icon.png": make_icon(180, maskable=True),
    }
    for name, image in outputs.items():
        path = IMG_DIR / name
        image.save(path, format="PNG", optimize=True)
        print(f"Wrote {path.relative_to(IMG_DIR.parents[1])} ({image.width}x{image.height})")


if __name__ == "__main__":
    main()
