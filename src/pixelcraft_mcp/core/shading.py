"""Auto-shading: bevel, sphere, cylinder, and organic form shading."""

from __future__ import annotations

import math

from PIL import Image as PILImage

from pixelcraft_mcp.core.color import RGBA, build_ramp
from pixelcraft_mcp.imageops import load_pixels

LIGHT_OFFSETS = {
    "top_left": (-1, -1),
    "top": (0, -1),
    "top_right": (1, -1),
    "left": (-1, 0),
    "right": (1, 0),
    "bottom_left": (-1, 1),
    "bottom": (0, 1),
    "bottom_right": (1, 1),
}


def _color_masks(img: PILImage.Image, target: RGBA | None) -> list[tuple[RGBA, set]]:
    """Group opaque pixels into (color, {(x,y)}) regions to shade."""
    px = load_pixels(img)
    groups: dict[tuple[int, int, int], set] = {}
    for y in range(img.height):
        for x in range(img.width):
            p = px[x, y]
            if p[3] == 0:
                continue
            if target is not None and p[:3] != target[:3]:
                continue
            groups.setdefault(p[:3], set()).add((x, y))
    return [((*rgb, 255), pts) for rgb, pts in groups.items()]


def _resolve_ramp(
    color: RGBA, ramp_colors: list[RGBA] | None, levels: int
) -> tuple[list[RGBA], int]:
    if ramp_colors:
        return ramp_colors, len(ramp_colors) // 2
    return build_ramp(color, 2 * levels + 1, 18.0)


def _resolve_form_ramp(color: RGBA, ramp_colors: list[RGBA] | None) -> tuple[list[RGBA], int]:
    """Ramp for the form modes. An explicit ramp is used whole; an auto ramp is
    5 steps around the region's own color, which then stays the base."""
    if ramp_colors:
        return ramp_colors, len(ramp_colors) // 2
    return build_ramp(color, 5, 18.0)


def shade_bevel(
    img: PILImage.Image,
    mask: set,
    ramp: list[RGBA],
    base_idx: int,
    light: str,
    levels: int,
    band_px: int,
) -> int:
    """Edge-band shading: pixels near the lit edge lighten, near the far edge
    darken, interior stays base. Thin features cancel to base naturally."""
    ox, oy = LIGHT_OFFSETS[light]
    px = load_pixels(img)
    changed = 0
    max_march = levels * band_px
    for x, y in mask:
        hi = lo = 0
        for k in range(1, max_march + 1):
            if hi == 0 and (x + k * ox, y + k * oy) not in mask:
                hi = levels - math.ceil(k / band_px) + 1
            if lo == 0 and (x - k * ox, y - k * oy) not in mask:
                lo = levels - math.ceil(k / band_px) + 1
            if hi and lo:
                break
        net = hi - lo
        if net:
            idx = max(0, min(len(ramp) - 1, base_idx + net))
            a = px[x, y][3]
            px[x, y] = (*ramp[idx][:3], a)
            changed += 1
    return changed


def _light_vector(light: str) -> tuple[float, float, float]:
    """Unit vector pointing TOWARD the light (screen y down, z out of screen)."""
    ox, oy = LIGHT_OFFSETS[light]
    lx, ly, lz = ox * 0.8, oy * 0.8, 1.0
    m = math.sqrt(lx * lx + ly * ly + lz * lz)
    return lx / m, ly / m, lz / m


def _band_shares(n: int, base_idx: int) -> list[float]:
    """How much of a region each ramp step covers, dark -> light.

    Encodes the 60/25/15 rule: the base step dominates, coverage falls off
    with distance from it, and the light side is kept smaller than the dark
    side so highlights stay accents. Every region shaded with the same ramp
    length gets the same proportions — that is what keeps a piece's shading
    consistent from one object to the next.
    """
    sigma = max(0.9, n / 3.2)
    w = []
    for i in range(n):
        d = (i - base_idx) / sigma
        share = math.exp(-d * d)
        if i > base_idx:
            share *= 0.45
        w.append(share)
    total = sum(w)
    return [x / total for x in w]


def _rank_quantize(
    img: PILImage.Image,
    mask: set,
    value: dict[tuple[int, int], float],
    ramp: list[RGBA],
    base_idx: int | None = None,
) -> int:
    """Paint the mask with ramp steps by brightness RANK, not by threshold.

    The light model only decides the ORDER of pixels from darkest to lightest;
    _band_shares decides how many land on each step. So bands always follow
    the form's contours, and the base color always covers most of the region,
    whatever the shape or size.
    """
    n = len(ramp)
    if base_idx is None:
        base_idx = n // 2
    shares = _band_shares(n, base_idx)
    order = sorted(mask, key=lambda p: (value[p], -p[1], p[0]))
    total = len(order)
    band: dict[tuple[int, int], int] = {}
    cum = 0.0
    idx = 0
    bound = shares[0] * total
    for rank, p in enumerate(order):
        while rank >= bound and idx < n - 1:
            idx += 1
            cum += shares[idx - 1]
            bound = (cum + shares[idx]) * total
        band[p] = idx
    _absorb_orphans(band)
    px = load_pixels(img)
    for (x, y), i in band.items():
        px[x, y] = (*ramp[i][:3], px[x, y][3])
    return total


def _absorb_orphans(band: dict[tuple[int, int], int]) -> None:
    """A pixel sharing its band with none of its 4 neighbours reads as noise,
    not form: fold it into the band most of its neighbours are in."""
    for _ in range(2):
        changes = {}
        for (x, y), i in band.items():
            nbs = [band[q] for q in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)) if q in band]
            if len(nbs) < 2 or i in nbs:
                continue
            best = max(set(nbs), key=lambda v: (nbs.count(v), -abs(v - i)))
            changes[(x, y)] = best
        if not changes:
            return
        band.update(changes)


def _lambert(nx: float, ny: float, nz: float, light_vec: tuple[float, float, float]) -> float:
    return nx * light_vec[0] + ny * light_vec[1] + nz * light_vec[2]


def shade_sphere(
    img: PILImage.Image,
    mask: set,
    ramp: list[RGBA],
    light: str,
    base_idx: int | None = None,
) -> int:
    """Light the region as an ellipsoid fitted to its bounding box: a lit cap
    toward the light, a terminator, and a core shadow on the far side. Good
    for fruit, heads, orbs."""
    xs = [p[0] for p in mask]
    ys = [p[1] for p in mask]
    cx, cy = (min(xs) + max(xs) + 1) / 2.0, (min(ys) + max(ys) + 1) / 2.0
    rx, ry = max(0.5, (max(xs) - min(xs) + 1) / 2.0), max(0.5, (max(ys) - min(ys) + 1) / 2.0)
    lv = _light_vector(light)
    value = {}
    for x, y in mask:
        nx, ny = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
        r2 = nx * nx + ny * ny
        if r2 >= 1.0:
            r = math.sqrt(r2)
            nx, ny, nz = nx / r, ny / r, 0.0
        else:
            nz = math.sqrt(1.0 - r2)
        value[(x, y)] = _lambert(nx, ny, nz, lv)
    return _rank_quantize(img, mask, value, ramp, base_idx)


def shade_cylinder(
    img: PILImage.Image,
    mask: set,
    ramp: list[RGBA],
    light: str,
    upright: bool,
    base_idx: int | None = None,
) -> int:
    """Cylinder shading per row (upright: bottles, trunks, standing limbs) or
    per column (on its side: barrels, logs). The lit band sits off-center
    toward the light and the far edge falls into core shadow, following the
    silhouette's own width at every row."""
    spans: dict[int, tuple[int, int]] = {}
    for x, y in mask:
        key, val = (y, x) if upright else (x, y)
        lo, hi = spans.get(key, (val, val))
        spans[key] = (min(lo, val), max(hi, val))
    lv = _light_vector(light)
    value = {}
    for x, y in mask:
        key, val = (y, x) if upright else (x, y)
        lo, hi = spans[key]
        half = (hi - lo + 1) / 2.0
        u = (val + 0.5 - (lo + half)) / half  # -1..1 across the cylinder
        u = max(-1.0, min(1.0, u))
        across, along = u, 0.0
        nz = math.sqrt(max(0.0, 1.0 - u * u))
        nx, ny = (across, along) if upright else (along, across)
        value[(x, y)] = _lambert(nx, ny, nz, lv)
    return _rank_quantize(img, mask, value, ramp, base_idx)


def shade_form(
    img: PILImage.Image,
    mask: set,
    ramp: list[RGBA],
    light: str,
    base_idx: int | None = None,
) -> int:
    """Shade ANY silhouette as a rounded volume.

    Builds a height field from each pixel's distance to the region's edge,
    domed so the rim falls off steeply, takes surface normals from its slope,
    and lights them. Lobes, waists, and limbs each round off on their own —
    a dragon's body, a cloud, a foliage clump or a pillow-free cloth fold
    without fitting a primitive first.
    """
    dist = _edge_distance(mask)
    peak = max(dist.values()) or 1.0
    height = {p: math.sqrt(max(0.0, d * (2.0 * peak - d))) for p, d in dist.items()}
    # The distance field has creases along the shape's medial axis; a couple
    # of blur passes inside the mask round them off so normals don't flip.
    for _ in range(2):
        height = {
            (x, y): sum(height.get((x + dx, y + dy), 0.0) for dx in (-1, 0, 1) for dy in (-1, 0, 1))
            / 9.0
            for (x, y) in height
        }
    lv = _light_vector(light)
    value = {}
    for x, y in mask:
        h = height[(x, y)]
        hl = height.get((x - 1, y), 0.0)
        hr = height.get((x + 1, y), 0.0)
        hu = height.get((x, y - 1), 0.0)
        hd = height.get((x, y + 1), 0.0)
        gx, gy = (hr - hl) / 2.0, (hd - hu) / 2.0
        m = math.sqrt(gx * gx + gy * gy + 1.0)
        value[(x, y)] = _lambert(-gx / m, -gy / m, 1.0 / m, lv) + 0.01 * h / peak
    return _rank_quantize(img, mask, value, ramp, base_idx)


def _edge_distance(mask: set) -> dict[tuple[int, int], float]:
    """Chamfer distance (3-4 weights) from each mask pixel to the outside."""
    inf = float("inf")
    d = {p: inf for p in mask}
    for x, y in mask:
        for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)):
            if (nx, ny) not in mask:
                d[(x, y)] = 1.0
                break
    order = sorted(mask, key=lambda p: (p[1], p[0]))
    fwd = ((-1, 0, 1.0), (0, -1, 1.0), (-1, -1, 1.4), (1, -1, 1.4))
    bwd = ((1, 0, 1.0), (0, 1, 1.0), (1, 1, 1.4), (-1, 1, 1.4))
    for seq, nb in ((order, fwd), (order[::-1], bwd)):
        for x, y in seq:
            best = d[(x, y)]
            for dx, dy, w in nb:
                q = d.get((x + dx, y + dy))
                if q is not None and q + w < best:
                    best = q + w
            d[(x, y)] = best
    return d
