"""Color parsing, hue-shifted shade ramps, and outline colors."""

from __future__ import annotations

import colorsys
import math
from collections.abc import Iterable

from PIL import ImageColor

RGBA = tuple[int, int, int, int]


def parse_color(value: str) -> RGBA:
    v = value.strip().lower()
    if v in ("transparent", "none"):
        return (0, 0, 0, 0)
    try:
        color = ImageColor.getcolor(value, "RGBA")
    except ValueError as exc:
        raise _unrecognized_color(value) from exc
    if isinstance(color, tuple) and len(color) == 4:
        return (color[0], color[1], color[2], color[3])
    # getcolor("RGBA") always returns four ints; this keeps the type honest.
    raise _unrecognized_color(value)


def _unrecognized_color(value: str) -> ValueError:
    return ValueError(
        f"Unrecognized color '{value}'. Use hex like '#1a1c2c' or '#1a1c2cff', "
        "a CSS name like 'crimson', or 'transparent'."
    )


def color_hex(rgba: RGBA) -> str:
    r, g, b, a = rgba
    return f"#{r:02x}{g:02x}{b:02x}" + (f"{a:02x}" if a != 255 else "")


def _rgb_to_hsl(rgb: tuple[int, int, int]) -> tuple[float, float, float]:
    """Returns (hue_degrees 0-360, saturation 0-1, lightness 0-1)."""
    h, light, s = colorsys.rgb_to_hls(rgb[0] / 255, rgb[1] / 255, rgb[2] / 255)
    return (h * 360.0, s, light)


def _hsl_to_rgb(h: float, s: float, light: float) -> tuple[int, int, int]:
    r, g, b = colorsys.hls_to_rgb(
        (h % 360.0) / 360.0, max(0.0, min(1.0, light)), max(0.0, min(1.0, s))
    )
    return (round(r * 255), round(g * 255), round(b * 255))


def _shift_hue(h: float, target: float, amount: float) -> float:
    """Rotate hue h toward target by up to `amount` degrees (shortest path)."""
    delta = ((target - h + 180.0) % 360.0) - 180.0
    if abs(delta) <= amount:
        return target
    return (h + math.copysign(amount, delta)) % 360.0


SHADOW_HUE = 250.0  # shadows bend toward blue/violet
HIGHLIGHT_HUE = 55.0  # highlights bend toward warm yellow


def build_ramp(base: RGBA, steps: int, hue_shift_deg: float) -> tuple[list[RGBA], int]:
    """Build a dark->light shading ramp around a base color.

    Uses the standard pixel-art recipe: shadows get darker, more saturated,
    and hue-shift toward blue/violet; highlights get lighter, less saturated,
    and hue-shift toward warm yellow. Returns (ramp, index_of_base_in_ramp).
    Near-gray bases (saturation < 0.02) stay gray so grayscale art is possible.
    """
    h0, s0, l0 = _rgb_to_hsl(base[:3])
    base_idx = steps // 2
    n_dark = base_idx
    n_light = steps - 1 - base_idx
    gray = s0 < 0.02

    ramp: list[RGBA] = [(*base[:3], 255)]

    h, s, light = h0, s0, l0
    for d in range(1, n_dark + 1):
        light = l0 - (l0 - 0.06) * (d / (n_dark + 0.6))
        if not gray:
            h = _shift_hue(h, SHADOW_HUE, hue_shift_deg)
            s = min(1.0, s0 + 0.10 * d + s0 * 0.15 * d)
        ramp.insert(0, (*_hsl_to_rgb(h, s, light), 255))

    h, s = h0, s0
    for u in range(1, n_light + 1):
        light = l0 + (0.95 - l0) * (u / (n_light + 0.7))
        if not gray:
            h = _shift_hue(h, HIGHLIGHT_HUE, hue_shift_deg * 0.8)
            s = max(0.0, s0 * (1 - 0.26 * u))
        ramp.append((*_hsl_to_rgb(h, s, light), 255))

    return ramp, base_idx


def darken_for_outline(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
    """Selective-outline color: a darker, cooler, slightly richer neighbor."""
    h, s, light = _rgb_to_hsl(rgb)
    if s >= 0.02:
        h = _shift_hue(h, SHADOW_HUE, 12.0)
        s = min(1.0, s + 0.08)
    return _hsl_to_rgb(h, s, light * 0.45)


def outline_color(
    rgb: tuple[int, int, int], palette: Iterable[tuple[int, int, int]]
) -> tuple[int, int, int]:
    """Selective-outline color for art of color `rgb`, reusing a color already
    in `palette` when one is close enough to pass for it. Without this, every
    shade the outline touches mints its own near-identical dark, and a sprite
    ends with a dozen outline colors nobody can tell apart."""
    want = darken_for_outline(rgb)
    best, best_d = None, 22.0
    for c in palette:
        d = color_distance(c, want)
        if d < best_d and _luma(c) <= _luma(rgb) - 20:
            best, best_d = c, d
    return best if best is not None else want


def color_distance(a: tuple[int, int, int], b: tuple[int, int, int]) -> float:
    """'Redmean' perceptual RGB distance — cheap and good enough for palettes."""
    rm = (a[0] + b[0]) / 2.0
    dr, dg, db = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return (
        math.sqrt((2 + rm / 256) * dr * dr + 4 * dg * dg + (2 + (255 - rm) / 256) * db * db) / 3.0
    )


def _luma(c: tuple[int, int, int]) -> float:
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]
