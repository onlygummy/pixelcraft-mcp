"""Small PIL mask and layer helpers shared by the outline and onion-skin tools."""

from __future__ import annotations

from typing import Optional

from PIL import Image as PILImage
from PIL import ImageChops


def shift_mask(mask: PILImage.Image, dx: int, dy: int) -> PILImage.Image:
    """Shift an L-mode mask without wrapping (edges clip to black)."""
    out = PILImage.new("L", mask.size, 0)
    out.paste(mask, (dx, dy))
    return out


def dilate(mask: PILImage.Image, corners: bool) -> PILImage.Image:
    shifts = [(1, 0), (-1, 0), (0, 1), (0, -1)]
    if corners:
        shifts += [(1, 1), (1, -1), (-1, 1), (-1, -1)]
    out = mask.copy()
    for dx, dy in shifts:
        out = ImageChops.lighter(out, shift_mask(mask, dx, dy))
    return out


def ghost(img: PILImage.Image, factor: float, tint: Optional[tuple[int, int, int, int]]) -> PILImage.Image:
    """A faded copy of a layer, optionally flattened to one tint color."""
    faded = img.getchannel("A").point(lambda a: int(a * factor))
    if tint is not None:
        out = PILImage.new("RGBA", img.size, (tint[0], tint[1], tint[2], 255))
    else:
        out = img.copy()
    out.putalpha(faded)
    return out
