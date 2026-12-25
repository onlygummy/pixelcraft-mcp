"""Style metrics: a read-only report of how a finished piece reads.

Complements `lint` (which finds things to fix). These numbers describe the
palette, luma ramp, hue shift, value spread, silhouette, outline, and dither
use without changing the image, so a model can compare drafts or confirm a
finish pass.
"""

from __future__ import annotations

from typing import Any

from PIL import Image as PILImage
from PIL import ImageChops

from pixelcraft_mcp.core.color import HIGHLIGHT_HUE, _luma, _rgb_to_hsl, color_distance
from pixelcraft_mcp.core.lint import NEAR_DUPLICATE, outline_stats
from pixelcraft_mcp.imageops import load_pixels

# Adjacent colors closer than this on the cube read as one dithered blend.
DITHER_DISTANCE = 32.0
# A luma gap between neighboring palette colors this large, and this share of
# the whole luma range, can band. The share keeps normal 5-step ramps quiet.
BANDING_GAP = 55.0
BANDING_SHARE = 0.45
# A palette luma range under this reads as flat or low-contrast.
FLAT_RANGE = 40.0
CHROMATIC_SATURATION = 0.15
CHROMA_MIN_LUMA_STEP = 8.0
WARM_HUE_SHIFT = 5.0


def _is_pure(rgb: tuple[int, int, int]) -> bool:
    """True for extreme colors: near-black, near-white, or neon saturated."""
    _, s, light = _rgb_to_hsl(rgb)
    return s >= 0.99 or light <= 0.02 or light >= 0.98


def _palette_metrics(counts: dict[tuple[int, int, int], int], max_colors: int) -> dict[str, Any]:
    colors = sorted(counts, key=lambda c: _luma(c))
    dupes = 0
    for i, a in enumerate(colors):
        for b in colors[i + 1 :]:
            if color_distance(a, b) < NEAR_DUPLICATE:
                dupes += 1
    lumas = [_luma(c) for c in colors]
    if lumas:
        luma_min, luma_max = lumas[0], lumas[-1]
        gaps = [lumas[i + 1] - lumas[i] for i in range(len(lumas) - 1)]
        largest_gap = max(gaps) if gaps else 0.0
    else:
        luma_min = luma_max = largest_gap = 0.0
    ramp = {
        "luma_min": round(luma_min, 1),
        "luma_max": round(luma_max, 1),
        "luma_range": round(luma_max - luma_min, 1),
        "largest_gap": round(largest_gap, 1),
    }
    pure = sum(1 for c in colors if _is_pure(c))
    return {
        "colors": len(colors),
        "over_budget": len(colors) > max_colors,
        "near_duplicate_pairs": dupes,
        "pure_colors": pure,
        "ramp": ramp,
        "_ordered_colors": colors,
        "_lumas": lumas,
    }


def _value_metrics(
    counts: dict[tuple[int, int, int], int], lumas: list[float], luma_range: float
) -> dict[str, float]:
    """Share of opaque pixels in the ramp's shadow, mid, and highlight thirds."""
    total = sum(counts.values())
    if total == 0 or luma_range <= 0:
        return {
            "shadow_percent": 0.0,
            "mid_percent": 100.0 if total else 0.0,
            "highlight_percent": 0.0,
        }
    base = lumas[0]
    bands = [0, 0, 0]
    for rgb, count in counts.items():
        pos = (_luma(rgb) - base) / luma_range
        bands[0 if pos < 1 / 3 else 1 if pos < 2 / 3 else 2] += count
    return {
        "shadow_percent": round(100.0 * bands[0] / total, 1),
        "mid_percent": round(100.0 * bands[1] / total, 1),
        "highlight_percent": round(100.0 * bands[2] / total, 1),
    }


def _warm_distance(hue: float) -> float:
    """Circular distance from a hue to the warm highlight target, in degrees."""
    diff = abs(hue - HIGHLIGHT_HUE) % 360.0
    return min(diff, 360.0 - diff)


def _hue_metrics(colors: list[tuple[int, int, int]]) -> dict[str, Any]:
    """Count luma-adjacent chromatic palette steps where the lighter one is warmer.

    Warmer means closer on the hue circle to the warm highlight target, so a
    ramp reads as warm-shifted wherever it moves toward that target.
    """
    chromatic = sum(1 for c in colors if _rgb_to_hsl(c)[1] >= CHROMATIC_SATURATION)
    pairs = warm = 0
    for i in range(len(colors) - 1):
        a, b = colors[i], colors[i + 1]
        ha, sa, _ = _rgb_to_hsl(a)
        hb, sb, _ = _rgb_to_hsl(b)
        if sa < CHROMATIC_SATURATION or sb < CHROMATIC_SATURATION:
            continue
        if _luma(b) - _luma(a) < CHROMA_MIN_LUMA_STEP:
            continue
        pairs += 1
        if _warm_distance(ha) - _warm_distance(hb) > WARM_HUE_SHIFT:
            warm += 1
    return {
        "chromatic_colors": chromatic,
        "hue_shift_pairs": pairs,
        "warm_shift_percent": round(100.0 * warm / pairs, 1) if pairs else None,
    }


def _silhouette_metrics(img: PILImage.Image) -> dict[str, Any]:
    w, h = img.size
    alpha = img.getchannel("A")
    mask = alpha.point(lambda a: 255 if a > 0 else 0)
    opaque = mask.histogram()[255]
    bbox = mask.getbbox()
    symmetry = 100.0
    bbox_text = None
    if bbox is not None:
        cropped = mask.crop(bbox)
        flipped = cropped.transpose(PILImage.Transpose.FLIP_LEFT_RIGHT)
        flipped = ImageChops.difference(cropped, flipped)
        changed = flipped.histogram()[255]
        total = cropped.width * cropped.height
        symmetry = round(100.0 * (1.0 - changed / total), 1) if total else 100.0
        bbox_text = f"{bbox[0]},{bbox[1]}-{bbox[2] - 1},{bbox[3] - 1}"
    return {
        "opaque_percent": round(100.0 * opaque / (w * h), 1) if w * h else 0.0,
        "bbox": bbox_text,
        "symmetry_percent": symmetry,
    }


def _dither_percent(img: PILImage.Image) -> float:
    """Share of opaque pixels touching a different, nearby-tone color.

    Only fully opaque pixels count; SPAA's semi-transparent edge blends are
    softening, not dithering.
    """
    w, h = img.size
    px = load_pixels(img)
    opaque = dithered = 0
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            if c[3] != 255:
                continue
            opaque += 1
            neighbours = [
                px[nx, ny]
                for nx, ny in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1))
                if 0 <= nx < w and 0 <= ny < h and px[nx, ny][3] == 255
            ]
            if any(
                n[:3] != c[:3] and color_distance(c[:3], n[:3]) < DITHER_DISTANCE
                for n in neighbours
            ):
                dithered += 1
    return round(100.0 * dithered / opaque, 1) if opaque else 0.0


def _tips(report: dict[str, Any]) -> list[str]:
    tips: list[str] = []
    ramp = report["ramp"]
    hue = report["hue"]
    outline = report["outline"]
    if report["near_duplicate_pairs"]:
        tips.append(
            f"{report['near_duplicate_pairs']} near-duplicate color pair(s) — merge them "
            "(lint fix=true) so each material reads as one ramp."
        )
    if report["over_budget"]:
        tips.append(
            f"{report['colors']} colors, over the {report['budget']} budget — snap with "
            "apply_palette or drop a ramp."
        )
    if ramp["luma_range"] < FLAT_RANGE:
        tips.append(
            f"palette luma range is only {ramp['luma_range']} — the piece reads flat; "
            "add a darker shadow and a lighter highlight step."
        )
    elif ramp["largest_gap"] >= max(BANDING_GAP, BANDING_SHARE * ramp["luma_range"]):
        tips.append(
            f"largest luma gap between palette colors is {ramp['largest_gap']} — a missing "
            "midtone can read as banding; add a ramp step."
        )
    warm = hue["warm_shift_percent"]
    if warm is not None and warm < 60.0:
        tips.append(
            f"only {warm}% of luma-adjacent color steps get warmer as they get lighter — "
            "shadows toward cool blue and highlights toward warm yellow (build_ramp) read "
            "more natural."
        )
    if report["pure_colors"]:
        tips.append(
            f"{report['pure_colors']} pure color(s) (black/white/neon saturated) — "
            "shift them off 0/255 so the piece keeps room to shade."
        )
    coverage = outline["coverage"]
    if coverage is not None and outline["edge_pixels"] >= 24 and 0.35 <= coverage <= 0.8:
        tips.append(
            f"outline covers {int(coverage * 100)}% of the silhouette — commit: run "
            "outline_sprite for a full outline, or leave none."
        )
    if not tips:
        tips.append("no style problems flagged — palette, ramp, and edges read clean")
    return tips


def style_report(img: PILImage.Image, max_colors: int = 16) -> dict[str, Any]:
    """Measure a canvas without changing it.

    Returns palette counts, ramp luma spread, value-band pixel shares, hue-shift
    consistency, silhouette stats, outline coverage, dither share, and tips.
    Palette-based measures look at fully opaque pixels only, so SPAA's
    semi-transparent edge blends do not add fake colors to a finished piece.
    """
    w, h = img.size
    px = load_pixels(img)
    counts: dict[tuple[int, int, int], int] = {}
    for y in range(h):
        for x in range(w):
            c = px[x, y]
            if c[3] != 255:
                continue
            counts[c[:3]] = counts.get(c[:3], 0) + 1
    palette = _palette_metrics(counts, max_colors)
    ordered = palette.pop("_ordered_colors")
    lumas = palette.pop("_lumas")
    ramp = palette["ramp"]
    coverage, edge = outline_stats(img)
    report: dict[str, Any] = {
        **palette,
        "budget": max_colors,
        "value": _value_metrics(counts, lumas, ramp["luma_range"]),
        "hue": _hue_metrics(ordered),
        "silhouette": _silhouette_metrics(img),
        "outline": {"coverage": coverage, "edge_pixels": edge},
        "dither_percent": _dither_percent(img),
    }
    report["tips"] = _tips(report)
    return report
