"""Small PIL mask and layer helpers shared by the outline and onion-skin tools."""

from __future__ import annotations

from typing import Any

from PIL import Image as PILImage
from PIL import ImageChops

from pixelcraft_mcp.core.color import RGBA


class Pixels:
    """Typed RGBA pixel view over a Pillow image.

    Pillow's stubs type a pixel as `float | tuple[int, ...]` and `load()` as
    optional, so every channel read would be a type error. Canvas images are
    always RGBA; this view checks the shape once and exposes clean RGBA.
    """

    def __init__(self, access: Any) -> None:
        self._access = access

    def __getitem__(self, xy: tuple[int, int]) -> RGBA:
        value = self._access[xy]
        if not isinstance(value, tuple) or len(value) != 4:
            raise TypeError(f"Expected an RGBA pixel at {xy}, got {value!r}.")
        return (value[0], value[1], value[2], value[3])

    def __setitem__(self, xy: tuple[int, int], value: RGBA) -> None:
        self._access[xy] = value


class MaskPixels:
    """Typed integer pixel view over an L or 1 mode mask image."""

    def __init__(self, access: Any) -> None:
        self._access = access

    def __getitem__(self, xy: tuple[int, int]) -> int:
        value = self._access[xy]
        if not isinstance(value, (int, float)):
            raise TypeError(f"Expected a mask pixel at {xy}, got {value!r}.")
        return int(value)

    def __setitem__(self, xy: tuple[int, int], value: int) -> None:
        self._access[xy] = value


def _pixel_access(img: PILImage.Image) -> Any:
    access = img.load()
    if access is None:
        raise ValueError("Image pixel access is unavailable.")
    return access


def load_pixels(img: PILImage.Image) -> Pixels:
    """Typed pixel access for an RGBA canvas image."""
    return Pixels(_pixel_access(img))


def load_mask_pixels(img: PILImage.Image) -> MaskPixels:
    """Typed pixel access for an L or 1 mode mask image."""
    return MaskPixels(_pixel_access(img))


def color_counts(img: PILImage.Image) -> list[tuple[int, RGBA]]:
    """(count, RGBA) pairs for an RGBA image, in no particular order."""
    counts: list[tuple[int, RGBA]] = []
    for count, color in img.getcolors(maxcolors=img.width * img.height) or []:
        if isinstance(color, tuple) and len(color) == 4:
            counts.append((count, (color[0], color[1], color[2], color[3])))
    return counts


def shift_rgba(img: PILImage.Image, dx: int, dy: int, *, wrap: bool = False) -> PILImage.Image:
    """Translate a canvas with transparent fill or wrapped edges."""
    if wrap:
        return ImageChops.offset(img, dx, dy)
    shifted = PILImage.new("RGBA", img.size)
    shifted.paste(img, (dx, dy))
    return shifted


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


def ghost(
    img: PILImage.Image, factor: float, tint: tuple[int, int, int, int] | None
) -> PILImage.Image:
    """A faded copy of a layer, optionally flattened to one tint color."""
    faded = img.getchannel("A").point(lambda a: int(a * factor))
    if tint is not None:
        out = PILImage.new("RGBA", img.size, (tint[0], tint[1], tint[2], 255))
    else:
        out = img.copy()
    out.putalpha(faded)
    return out


def changed_mask(before: PILImage.Image, after: PILImage.Image) -> PILImage.Image:
    """L mask, nonzero wherever any channel differs. getbbox() on RGBA looks
    only at alpha, so a color-only edit would otherwise read as no change."""
    bands = ImageChops.difference(before, after).split()
    mask = bands[0]
    for band in bands[1:]:
        mask = ImageChops.lighter(mask, band)
    return mask
