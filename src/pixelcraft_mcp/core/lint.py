"""Lint: the consistency problems that make pixel art look amateur."""

from __future__ import annotations

from PIL import Image as PILImage

from pixelcraft_mcp.core.color import RGBA, _luma, color_distance, color_hex
from pixelcraft_mcp.imageops import Pixels, load_pixels

NEAR_DUPLICATE = 14.0  # redmean distance under which two colors read as one
STRAY_CONTRAST = 40.0  # an orphan pixel closer than this to its surroundings is noise
# The issues entry lint returns when a piece has nothing to fix; callers that
# only want real problems compare against it instead of parsing text.
NO_ISSUES_NOTE = "none — palette is tight and edges are clean"

_PARTNER_OFFSETS = [(dx, dy) for dy in range(-2, 3) for dx in range(-2, 3) if dx or dy] + [
    (4, 0),
    (-4, 0),
    (0, 4),
    (0, -4),
    (4, 4),
    (-4, -4),
    (4, -4),
    (-4, 4),
]


def _has_partner(px: Pixels, x: int, y: int, w: int, h: int, c: RGBA) -> bool:
    """Dither and texture always have a same-colored pixel close by on their
    pattern; a speck of noise does not."""
    for dx, dy in _PARTNER_OFFSETS:
        if 0 <= x + dx < w and 0 <= y + dy < h:
            q = px[x + dx, y + dy]
            if q[3] and q[:3] == c[:3]:
                return True
    return False


def outline_stats(img: PILImage.Image) -> tuple[float | None, int]:
    """Outline coverage of the silhouette edge: share of edge pixels that read
    as outline (near 0 = no outline, near 1 = full; in between is a
    half-finished outline), plus the edge pixel count.

    Only fully opaque pixels count: SPAA's semi-transparent softening sits
    outside the outline, so letting it act as the silhouette edge would
    dilute a finished outline into a false "half-finished" verdict. An edge
    pixel reads as outline when it is clearly darker than its brightest solid
    4-neighbor; comparing against every neighbor keeps pointy selective
    outlines honest, where the pixel just inward is another outline pixel.
    """
    w, h = img.size
    px = load_pixels(img)
    edge = dark = 0
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            if c[3] != 255:
                continue
            outside = [
                (dx, dy)
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if not (0 <= x + dx < w and 0 <= y + dy < h) or px[x + dx, y + dy][3] != 255
            ]
            if not outside:
                continue
            edge += 1
            neighbors = [
                px[x + dx, y + dy]
                for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                if 0 <= x + dx < w and 0 <= y + dy < h
            ]
            brightest = max((_luma(n[:3]) for n in neighbors if n[3] == 255), default=None)
            if brightest is not None and _luma(c[:3]) < brightest - 8:
                dark += 1
    coverage = round(dark / edge, 2) if edge else None
    return coverage, edge


def lint(img: PILImage.Image, max_colors: int = 16, fix: bool = False) -> dict[str, object]:
    """Find (and optionally fix) what makes a piece look inconsistent.

    * near-duplicate colors — two colors no viewer can tell apart split one
      material into noise and waste the palette; fix merges the rarer into the
      commoner.
    * stray pixels — a pixel with no same-colored pixel within 2px that
      barely contrasts with its surroundings: noise, not detail. High-contrast
      lone pixels (eyes, sparkles, glints) are deliberate and left alone;
      dither and texture always have a partner within 2px and are left alone
      too. Fix paints them with the
      surrounding color.
    * color budget, partial alpha, and outline coverage are reported.

    Palette-based checks (near-duplicates, color budget, stray cleanup) look
    at fully opaque pixels only: SPAA writes semi-transparent edge blends whose
    intermediate RGB values are not palette colors, and counting them would
    invent near-duplicates and glitches right after a finish pass.
    """
    if img.getchannel("A").getbbox() is None:
        # Fully transparent canvas: all counts and edges are empty.
        blank: dict[str, object] = {
            "score": 100,
            "colors": 0,
            "near_duplicates": 0,
            "strays": 0,
            "outline_coverage": None,
            "issues": [NO_ISSUES_NOTE],
        }
        if fix:
            blank["fixed"] = {"merged_colors": 0, "strays_cleaned": 0}
        return blank

    w, h = img.size
    px = load_pixels(img)
    counts: dict[tuple[int, int, int], int] = {}
    partial = 0
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            if c[3] == 0:
                continue
            if c[3] < 255:
                partial += 1
                continue
            counts[c[:3]] = counts.get(c[:3], 0) + 1

    issues: list[str] = []
    fixed = {"merged_colors": 0, "strays_cleaned": 0}

    colors = sorted(counts, key=lambda c: -counts[c])
    dupes = []
    merge: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    for i, a in enumerate(colors):
        for b in colors[i + 1 :]:
            if b in merge or a in merge:
                continue
            d = color_distance(a, b)
            if d < NEAR_DUPLICATE:
                dupes.append((a, b, d))
                merge[b] = a  # b is rarer (colors sorted by count)
    if dupes:
        issues.append(
            f"{len(dupes)} near-duplicate color pair(s) — merge them so each material "
            "reads as one ramp: "
            + ", ".join(
                f"{color_hex((*b, 255))}({counts[b]}px)->{color_hex((*a, 255))}"
                for a, b, _ in dupes[:8]
            )
        )
        if fix:
            for y in range(h):
                for x in range(w):
                    c = px[x, y]
                    # Leave SPAA's semi-transparent blends out of the merge.
                    if c[3] == 255 and c[:3] in merge:
                        px[x, y] = merge[c[:3]] + (c[3],)
            fixed["merged_colors"] = len(merge)

    strays = []
    snap = load_pixels(img.copy()) if fix else px
    for y in range(h):
        for x in range(w):
            c = snap[x, y]
            if c[3] != 255:
                continue  # SPAA softening and transparent pixels are not strays
            nbs = [
                snap[x + dx, y + dy]
                for dx in (-1, 0, 1)
                for dy in (-1, 0, 1)
                if (dx or dy) and 0 <= x + dx < w and 0 <= y + dy < h
            ]
            if len(nbs) < 8:
                continue
            opaque = [n[:3] for n in nbs if n[3] == 255]
            if len(opaque) < 6:
                continue  # an edge pixel; the silhouette is the outline's business
            if _has_partner(snap, x, y, w, h, c):
                continue
            major = max(set(opaque), key=opaque.count)
            if opaque.count(major) >= 5 and color_distance(c[:3], major) < STRAY_CONTRAST:
                strays.append((x, y, major))
    if strays:
        issues.append(
            f"{len(strays)} stray pixel(s) — lone, low-contrast specks that read as "
            "noise, e.g. at " + ", ".join(f"({x},{y})" for x, y, _ in strays[:10])
        )
        if fix:
            for x, y, major in strays:
                px[x, y] = (*major, px[x, y][3])
            fixed["strays_cleaned"] = len(strays)

    if fix:
        # Merges and stray cleanup can each remove a color, so count the
        # post-fix opaque palette directly instead of adjusting `counts`.
        n_colors = len({px[x, y][:3] for y in range(h) for x in range(w) if px[x, y][3] == 255})
    else:
        n_colors = len(counts)
    if n_colors > max_colors:
        issues.append(
            f"{n_colors} colors, over the {max_colors} budget — snap with "
            "apply_palette or merge ramps."
        )
    if partial:
        issues.append(
            f"{partial} semi-transparent pixel(s). Fine if they are SPAA edge softening; "
            "anywhere else they blend unpredictably over backgrounds."
        )

    # Outline coverage: near 0 = no outline, near 1 = full; in between is a
    # half-finished outline, the most common inconsistency.
    coverage, edge = outline_stats(img)
    if coverage is not None and edge >= 24 and 0.35 <= coverage <= 0.8:
        issues.append(
            f"outline covers {int(coverage * 100)}% of the silhouette — commit: run "
            "outline_sprite for a full outline, or leave none."
        )

    score = 100
    score -= min(30, 3 * len(dupes))
    score -= min(30, 2 * len(strays))
    score -= min(20, 2 * max(0, n_colors - max_colors))
    if coverage is not None and edge >= 24 and 0.35 <= coverage <= 0.8:
        score -= 10
    report: dict[str, object] = {
        "score": max(0, score),
        "colors": n_colors,
        "near_duplicates": len(dupes),
        "strays": len(strays),
        "outline_coverage": coverage,
        "issues": issues or [NO_ISSUES_NOTE],
    }
    if fix:
        report["fixed"] = fixed
    return report
