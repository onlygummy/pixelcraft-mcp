"""Deterministic 16x16 sprite recipe renderer."""

from __future__ import annotations

from typing import Literal

from PIL import Image

from pixelcraft_mcp.core.color import parse_color
from pixelcraft_mcp.core.grid import paint_grid

RECIPE_SIZE = 16
Blade = Literal["straight", "broad"]
Material = Literal["wood", "iron", "gold"]
RecipeLight = Literal["top_left", "bottom_right"]

# Entries run from contour through shadow and base to the brightest accent.
_BLADE_COLORS: dict[Material, tuple[str, str, str, str]] = {
    "wood": ("#392526", "#754539", "#aa6b43", "#d4975b"),
    "iron": ("#252b3e", "#566c86", "#8ba6b7", "#d5e7db"),
    "gold": ("#493043", "#9d573b", "#d7993e", "#ffe29a"),
}
_FITTINGS = {
    "G": "#3e2939",
    "g": "#97613d",
    "A": "#d4a25a",
    "R": "#332635",
    "r": "#594052",
    "W": "#886b70",
}
_NEIGHBORS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def _part(x: int, y: int, blade: Blade) -> str:
    """Assign the blade, guard, grip, or pommel along a diagonal axis."""
    length = x - y
    across = abs(x + y - (RECIPE_SIZE - 1))
    if -2 <= length <= 13 and across <= min((14 - length) // 2, 3 if blade == "straight" else 4):
        return "blade"
    if -6 <= length <= -3 and across <= (6 if length in (-5, -4) else 5):
        return "guard"
    if -9 <= length <= -7 and across <= 2:
        return "grip"
    if -11 <= length <= -10 and across <= 2:
        return "pommel"
    return ""


def _tone(part: str, x: int, y: int, side: int, edge: bool, material: Material) -> str:
    if part == "blade":
        if edge:
            return "O"
        length = x - y
        if material == "wood":
            # Stagger the highlight along the length to suggest grain.
            return "H" if side < 0 and length % 6 < 3 else "S" if side > 0 else "B"
        if side < 0 or (side == 0 and length >= 9):
            return "H"
        return "S" if side > 0 else "B"
    if part == "grip":
        if edge:
            return "R"
        return "W" if (x - y) % 4 == 2 else "r"
    if edge:
        return "G"
    return "A" if side <= 0 else "g"


def render_sword_v1(blade: Blade, material: Material, light: RecipeLight) -> Image.Image:
    """Render a diagonal item sprite with geometry independent of material and light."""
    parts = {
        (x, y): part
        for y in range(RECIPE_SIZE)
        for x in range(RECIPE_SIZE)
        if (part := _part(x, y, blade))
    }
    direction = 1 if light == "top_left" else -1
    rows = []
    for y in range(RECIPE_SIZE):
        row = []
        for x in range(RECIPE_SIZE):
            part = parts.get((x, y))
            if part is None:
                row.append(".")
                continue
            edge = any((x + dx, y + dy) not in parts for dx, dy in _NEIGHBORS)
            side = (x + y - (RECIPE_SIZE - 1)) * direction
            row.append(_tone(part, x, y, side, edge, material))
        rows.append("".join(row))

    colors = dict(zip("OSBH", _BLADE_COLORS[material], strict=True)) | _FITTINGS
    img = Image.new("RGBA", (RECIPE_SIZE, RECIPE_SIZE))
    paint_grid(img, 0, 0, rows, {key: parse_color(color) for key, color in colors.items()})
    return img
