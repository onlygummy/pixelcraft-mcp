"""Pixel measurements for inspection, comparison, and alignment planning."""

from __future__ import annotations

from array import array
from collections import Counter
from heapq import nsmallest
from itertools import groupby

from PIL import Image

from pixelcraft_mcp.core.color import RGBA, _luma, color_hex
from pixelcraft_mcp.imageops import changed_mask, load_mask_pixels, load_pixels

Box = tuple[int, int, int, int]


def bounds(box: Box) -> dict[str, int]:
    left, top, right, bottom = box
    return {"x": left, "y": top, "width": right - left, "height": bottom - top}


def occupancy(img: Image.Image, alpha_min: int) -> Image.Image:
    return img.getchannel("A").point([int(alpha >= alpha_min) for alpha in range(256)])


def components(mask: Image.Image, limit: int) -> dict:
    """Summarize 4-connected components, largest first with row-major tie breaks."""
    width, height = mask.size
    remaining = bytearray(mask.tobytes())
    count = specks = 0

    # Keep only the best few region records, even for a checkerboard.
    def scan():
        nonlocal count, specks
        for start in range(len(remaining)):
            if not remaining[start]:
                continue
            remaining[start] = 0
            stack = [start]
            left = right = start % width
            top = bottom = start // width
            area = 0
            while stack:
                index = stack.pop()
                y, x = divmod(index, width)
                left, right = min(left, x), max(right, x)
                top, bottom = min(top, y), max(bottom, y)
                area += 1
                for neighbor, in_bounds in (
                    (index - 1, x > 0),
                    (index + 1, x + 1 < width),
                    (index - width, y > 0),
                    (index + width, y + 1 < height),
                ):
                    if in_bounds and remaining[neighbor]:
                        remaining[neighbor] = 0
                        stack.append(neighbor)
            count += 1
            specks += area == 1
            yield (-area, start, (left, top, right + 1, bottom + 1))

    regions = nsmallest(limit, scan())
    box = mask.getbbox()
    return {
        "bounds": bounds(box) if box is not None else None,
        "pixels": mask.histogram()[1],
        "count": count,
        "single_pixels": specks,
        "largest": [{**bounds(region), "pixels": -area} for area, _, region in regions],
    }


def _occupied_runs(profile: bytes) -> list[tuple[int, int]]:
    runs = []
    start = None
    for index, value in enumerate(profile + b"\0"):
        if value and start is None:
            start = index
        elif not value and start is not None:
            runs.append((start, index))
            start = None
    return runs


def sheet_regions(mask: Image.Image, limit: int) -> dict:
    """Split at full transparent gutters, allowing independent columns in each row."""
    pending = [(0, 0, *mask.size)]
    regions: list[Box] = []
    count = 0
    while pending:
        left, top, right, bottom = pending.pop()
        crop = mask.crop((left, top, right, bottom))
        box = crop.getbbox()
        if box is None:
            continue
        x0, y0, x1, y1 = box
        left, top, right, bottom = left + x0, top + y0, left + x1, top + y1
        crop = crop.crop(box)
        # BOX downsampling rounds tiny averages to zero. Max projections via
        # getprojection preserve even a single occupied pixel in a long gutter.
        columns, rows = crop.getprojection()
        yruns = _occupied_runs(bytes(rows))
        if len(yruns) > 1:
            pending.extend((left, top + lo, right, top + hi) for lo, hi in reversed(yruns))
            continue
        xruns = _occupied_runs(bytes(columns))
        if len(xruns) > 1:
            pending.extend((left + lo, top, left + hi, bottom) for lo, hi in reversed(xruns))
            continue
        count += 1
        if len(regions) < limit:
            regions.append((left, top, right, bottom))
    return {"count": count, "regions": [bounds(box) for box in regions]}


def _visible(pixel: RGBA) -> RGBA:
    return pixel if pixel[3] else (0, 0, 0, 0)


def compare(before: Image.Image, after: Image.Image, region: Box, limit: int) -> dict:
    if before.size != after.size:
        raise ValueError("before and after must have the same canvas dimensions.")
    width, height = before.size
    x0, y0, x1, y1 = region
    if not (0 <= x0 < x1 <= width and 0 <= y0 < y1 <= height):
        raise ValueError("expected_region must lie inside both canvases.")
    mask = changed_mask(before, after)
    candidate = mask.getbbox()
    counts: Counter[str] = Counter()
    samples = []
    outside = 0
    if candidate is not None:
        old, new = load_pixels(before), load_pixels(after)
        pixels = load_mask_pixels(mask)
        left, top, right, bottom = candidate
        for y in range(top, bottom):
            for x in range(left, right):
                if not pixels[x, y]:
                    continue
                a, b = old[x, y], new[x, y]
                if not (a[3] or b[3]):
                    pixels[x, y] = 0
                    continue
                kind = "added" if not a[3] else "removed" if not b[3] else "modified"
                counts[kind] += 1
                outside += not (x0 <= x < x1 and y0 <= y < y1)
                if len(samples) < limit:
                    samples.append({"x": x, "y": y, "kind": kind})
    box = mask.getbbox()
    return {
        "bounds": bounds(box) if box is not None else None,
        "changed": counts.total(),
        "added": counts["added"],
        "removed": counts["removed"],
        "modified": counts["modified"],
        "outside_region": outside,
        "samples": samples,
    }


def alignment(mask: Image.Image, box: Box, dx: int, dy: int) -> dict[str, int]:
    left, top, right, bottom = box
    width, height = mask.size
    kept_box = (max(left, -dx), max(top, -dy), min(right, width - dx), min(bottom, height - dy))
    clipped = 0
    if kept_box != box:
        kept = 0
        if kept_box[0] < kept_box[2] and kept_box[1] < kept_box[3]:
            kept = mask.crop(kept_box).histogram()[1]
        clipped = mask.histogram()[1] - kept
    return {"dx": dx, "dy": dy, "clipped_pixels": clipped}


def _rgb_number(pixel: RGBA) -> int:
    return (pixel[0] << 16) | (pixel[1] << 8) | pixel[2]


def _pair_colors(pair: int) -> tuple[RGBA, RGBA]:
    red_mask = 0xFF
    return (
        ((pair >> 40) & red_mask, (pair >> 32) & red_mask, (pair >> 24) & red_mask, 255),
        ((pair >> 16) & red_mask, (pair >> 8) & red_mask, pair & red_mask, 255),
    )


def edge_contrast(img: Image.Image, limit: int) -> dict:
    """Count horizontal/vertical contacts between distinct, fully opaque colors."""
    pixels = load_pixels(img)
    width, height = img.size
    position_bits = (width * height * 2 - 1).bit_length()
    position_mask = (1 << position_bits) - 1
    pair_mask = (1 << 40) - 1

    # An unordered RGB pair is 48 bits. Use its high byte to choose a bucket,
    # leaving room in each 64-bit record for the pixel index and direction.
    # This stores eight bytes per contact and only one sorted bucket at a time.
    buckets = [array("Q") for _ in range(256)]
    contacts = 0
    for y in range(height):
        for x in range(width):
            a = pixels[x, y]
            if a[3] != 255:
                continue
            first = _rgb_number(a)
            for direction, (nx, ny) in enumerate(((x + 1, y), (x, y + 1))):
                if nx >= width or ny >= height:
                    continue
                b = pixels[nx, ny]
                if b[3] != 255 or a == b:
                    continue
                low, high = sorted((first, _rgb_number(b)))
                pair = (low << 24) | high
                position = (y * width + x) * 2 + direction
                buckets[pair >> 40].append(((pair & pair_mask) << position_bits) | position)
                contacts += 1

    pair_count = 0

    def ranked_pairs():
        nonlocal pair_count
        for prefix, bucket in enumerate(buckets):
            records = sorted(bucket)
            del bucket[:]
            for suffix, group in groupby(records, key=lambda record: record >> position_bits):
                position = next(group) & position_mask
                count = 1 + sum(1 for _ in group)  # noqa: B031 - count the records after the first
                pair = (prefix << 40) | suffix
                a, b = _pair_colors(pair)
                pair_count += 1
                yield abs(_luma(a[:3]) - _luma(b[:3])), -count, pair, position
            del records

    ranked = nsmallest(max(1, limit), ranked_pairs())
    weakest = []
    for gap, negative_count, pair, position in ranked[:limit]:
        pixel, direction = divmod(position, 2)
        y, x = divmod(pixel, width)
        weakest.append(
            {
                "colors": [color_hex(color) for color in _pair_colors(pair)],
                "luma_gap": round(gap, 2),
                "contacts": -negative_count,
                "example": (x, y, x + (direction == 0), y + (direction == 1)),
            }
        )
    return {"contacts": contacts, "pair_count": pair_count, "weakest": weakest}


def tile_seams(img: Image.Image, limit: int) -> dict:
    pixels = load_pixels(img)
    width, height = img.size
    across = [y for y in range(height) if _visible(pixels[0, y]) != _visible(pixels[width - 1, y])]
    down = [x for x in range(width) if _visible(pixels[x, 0]) != _visible(pixels[x, height - 1])]
    return {
        "left_right": {"count": len(across), "offsets": across[:limit]},
        "top_bottom": {"count": len(down), "offsets": down[:limit]},
    }


def symmetry(img: Image.Image, axis: str, limit: int) -> dict:
    """Compare mirrored pairs around the canvas midpoint, once per pair."""
    pixels = load_pixels(img)
    width, height = img.size
    checked = different = 0
    samples = []
    x_span, y_span = (width // 2, height) if axis == "vertical" else (width, height // 2)
    for y in range(y_span):
        for x in range(x_span):
            mx, my = (width - 1 - x, y) if axis == "vertical" else (x, height - 1 - y)
            a, b = _visible(pixels[x, y]), _visible(pixels[mx, my])
            checked += bool(a[3] or b[3])
            if a != b:
                different += 1
                if len(samples) < limit:
                    samples.append((x, y, mx, my))
    return {"axis": axis, "checked": checked, "different": different, "samples": samples}
