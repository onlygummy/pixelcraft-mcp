"""Ordered dithering and gradient fills."""

from __future__ import annotations

import math

from PIL import Image as PILImage

from pixelcraft_mcp.core.color import RGBA
from pixelcraft_mcp.imageops import load_pixels

_BAYER2 = [[0, 2], [3, 1]]
_BAYER4 = [
    [0, 8, 2, 10],
    [12, 4, 14, 6],
    [3, 11, 1, 9],
    [15, 7, 13, 5],
]
_CHECKER = [[0.25, 0.75], [0.75, 0.25]]


def _dither_threshold(pattern: str, x: int, y: int) -> float | None:
    """Threshold in (0,1) for canvas position (x,y), or None for no dithering."""
    if pattern == "none":
        return None
    if pattern == "checker":
        return _CHECKER[y % 2][x % 2]
    if pattern == "bayer2":
        return (_BAYER2[y % 2][x % 2] + 0.5) / 4.0
    if pattern == "bayer4":
        return (_BAYER4[y % 4][x % 4] + 0.5) / 16.0
    raise ValueError(f"Unknown dither pattern '{pattern}'.")


def paint_gradient(
    img: PILImage.Image,
    rect: tuple[int, int, int, int],
    colors: list[RGBA],
    kind: str,
    angle_deg: float,
    center: tuple[float, float] | None,
    radius: float | None,
    dither: str,
    paint_over: str,
    target: RGBA | None = None,
) -> int:
    """Paint a quantized, optionally dithered gradient into rect. Returns pixel count."""
    x0, y0, w, h = rect
    n = len(colors)
    px = load_pixels(img)

    if kind == "linear":
        dx = math.cos(math.radians(angle_deg))
        dy = math.sin(math.radians(angle_deg))
        corners = [(cx, cy) for cx in (x0, x0 + w - 1) for cy in (y0, y0 + h - 1)]
        projs = [cx * dx + cy * dy for cx, cy in corners]
        lo, hi = min(projs), max(projs)
        span = (hi - lo) or 1.0

        def t_at(x: int, y: int) -> float:
            return (x * dx + y * dy - lo) / span
    else:  # radial
        ccx, ccy = center if center else (x0 + (w - 1) / 2.0, y0 + (h - 1) / 2.0)
        rad: float = (
            radius
            if radius is not None
            else max(
                math.hypot(cx - ccx, cy - ccy) for cx in (x0, x0 + w - 1) for cy in (y0, y0 + h - 1)
            )
            or 1.0
        )

        def t_at(x: int, y: int) -> float:
            return min(1.0, math.hypot(x - ccx, y - ccy) / rad)

    painted = 0
    for y in range(y0, min(y0 + h, img.height)):
        for x in range(x0, min(x0 + w, img.width)):
            if x < 0 or y < 0:
                continue
            cur = px[x, y]
            if paint_over == "opaque" and cur[3] == 0:
                continue
            if paint_over == "transparent" and cur[3] != 0:
                continue
            if target is not None and (cur[3] == 0 or cur[:3] != target[:3]):
                continue
            t = t_at(x, y)
            v = t * (n - 1)
            i = min(int(v), n - 1)
            frac = v - i
            thr = _dither_threshold(dither, x, y)
            if thr is None:
                idx = min(n - 1, i + (1 if frac >= 0.5 else 0))
            else:
                idx = min(n - 1, i + (1 if frac > thr else 0))
            if colors[idx][3] == 0:
                continue  # 'transparent' in a gradient means fade out: leave the pixel as-is
            px[x, y] = colors[idx]
            painted += 1
    return painted
