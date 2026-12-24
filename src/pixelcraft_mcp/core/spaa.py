"""Sub-pixel anti-aliasing (SPAA)."""

from __future__ import annotations

from typing import Optional, Tuple
from PIL import Image as PILImage
from pixelcraft_mcp.core.color import RGBA


def _lerp(a: Tuple[int, int, int], b: Tuple[int, int, int], t: float) -> Tuple[int, int, int]:
    return (
        round(a[0] + (b[0] - a[0]) * t),
        round(a[1] + (b[1] - a[1]) * t),
        round(a[2] + (b[2] - a[2]) * t),
    )

def apply_spaa(
    img: PILImage.Image,
    strength: float,
    background: Optional[RGBA],
    edges: bool,
    interior: bool,
) -> Tuple[int, int]:
    """Soften diagonal staircase corners by placing intermediate pixels.

    Two independent passes, both reading from a pristine snapshot so results
    don't cascade:

    * edges — a background pixel wedged in the elbow of a step (exactly two
      art neighbours, one horizontal and one vertical) is filled with a
      partial-strength version of that art. With `background=None` the fill
      uses partial ALPHA rather than a baked-in background color, so the
      sprite still anti-aliases correctly over any backdrop.
    * interior — an art pixel that juts one step into a neighbouring flat
      color region is blended toward that region, smoothing color boundaries
      inside the sprite.

    Returns (edge_pixels, interior_pixels).
    """
    src = img.copy()
    sp = src.load()
    dp = img.load()
    w, h = img.size

    def is_bg(px: RGBA) -> bool:
        return px[3] == 0 if background is None else px[:3] == background[:3]

    def neighbors4(x: int, y: int):
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if 0 <= nx < w and 0 <= ny < h:
                yield nx, ny, sp[nx, ny]

    edge_n = interior_n = 0

    if edges:
        for y in range(h):
            for x in range(w):
                if not is_bg(sp[x, y]):
                    continue
                horiz = [p for nx, ny, p in neighbors4(x, y) if ny == y and not is_bg(p)]
                vert = [p for nx, ny, p in neighbors4(x, y) if nx == x and not is_bg(p)]
                # exactly one horizontal + one vertical art neighbour = step elbow
                if len(horiz) != 1 or len(vert) != 1:
                    continue
                a, b = horiz[0], vert[0]
                art = _lerp(a[:3], b[:3], 0.5)
                if background is None:
                    dp[x, y] = art + (round(255 * strength),)
                else:
                    dp[x, y] = _lerp(background[:3], art, strength) + (255,)
                edge_n += 1

    if interior:
        for y in range(h):
            for x in range(w):
                cur = sp[x, y]
                if is_bg(cur):
                    continue
                others = [
                    p for _, _, p in neighbors4(x, y)
                    if not is_bg(p) and p[:3] != cur[:3]
                ]
                if len(others) != 2:
                    continue
                if others[0][:3] != others[1][:3]:
                    continue
                dp[x, y] = _lerp(cur[:3], others[0][:3], strength) + (cur[3],)
                interior_n += 1

    return edge_n, interior_n
