"""ASCII grid codec: draw from a text grid and read a region back as text."""

from __future__ import annotations

from PIL import Image as PILImage

from pixelcraft_mcp.core.color import RGBA, color_hex
from pixelcraft_mcp.imageops import load_pixels

ASCII_GLYPHS = "#@XOx%&*+=o^~ABCDEFGHJKLMNPQRSTUVWYZabcdefghjkmnpqrstuvwyz23456789?!/\\|<>()[]{}"

MAX_ASCII_PIXELS = 16384  # 128x128


def ascii_view(img: PILImage.Image, region: tuple[int, int, int, int]) -> str:
    """Render a region as a labeled character grid with a color legend."""
    x0, y0, w, h = region
    if w * h > MAX_ASCII_PIXELS:
        raise ValueError(
            f"Region {w}x{h} has {w * h} pixels; ascii view is capped at "
            f"{MAX_ASCII_PIXELS} (e.g. 128x128). Pass a smaller region."
        )
    px = load_pixels(img)
    counts: dict[tuple[int, int, int, int], int] = {}
    for y in range(y0, y0 + h):
        for x in range(x0, x0 + w):
            p = px[x, y]
            key = (0, 0, 0, 0) if p[3] == 0 else p
            counts[key] = counts.get(key, 0) + 1
    opaque = sorted((c for c in counts if c[3] != 0), key=lambda c: counts[c], reverse=True)
    if len(opaque) > len(ASCII_GLYPHS):
        raise ValueError(
            f"Region has {len(opaque)} distinct colors; ascii view supports up to "
            f"{len(ASCII_GLYPHS)}. Run apply_palette first, or view a smaller region."
        )
    charmap = {c: ASCII_GLYPHS[i] for i, c in enumerate(opaque)}
    charmap[(0, 0, 0, 0)] = "."

    tens = "     " + "".join(
        str(((x0 + i) // 10) % 10) if (x0 + i) % 10 == 0 else " " for i in range(w)
    )
    ones = "     " + "".join(str((x0 + i) % 10) for i in range(w))
    lines = [tens, ones]
    for y in range(y0, y0 + h):
        row = "".join(
            charmap[(0, 0, 0, 0) if px[x, y][3] == 0 else px[x, y]] for x in range(x0, x0 + w)
        )
        lines.append(f"{y:>4} {row}")
    legend = ["", "legend:", "  . = transparent"]
    legend += [f"  {charmap[c]} = {color_hex(c)}  ({counts[c]} px)" for c in opaque]
    return "\n".join(lines + legend)


def paint_grid(
    img: PILImage.Image,
    x0: int,
    y0: int,
    rows: list[str],
    legend: dict[str, RGBA],
) -> tuple[int, int]:
    """Paint an ASCII grid at (x0, y0). '.' and ' ' skip (unless remapped in
    legend). Returns (painted, skipped_out_of_bounds)."""
    px = load_pixels(img)
    painted = skipped = 0
    for ry, row in enumerate(rows):
        for rx, ch in enumerate(row):
            if ch not in legend:
                if ch in (".", " "):
                    continue
                raise ValueError(
                    f"Character '{ch}' (row {ry}, column {rx}) is not in the legend. "
                    "Every non-'.'/non-space character must be mapped to a color."
                )
            x, y = x0 + rx, y0 + ry
            if x < 0 or y < 0 or x >= img.width or y >= img.height:
                skipped += 1
                continue
            px[x, y] = legend[ch]
            painted += 1
    return painted, skipped
