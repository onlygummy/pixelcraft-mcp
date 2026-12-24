"""Loop quality metrics: per-frame pixel changes and a seam verdict.

A loop's seam is the transition from the last frame back to the first. The
verdict compares that seam change against the transitions inside the loop
instead of a fixed pixel threshold, so it works for both a small 16px sprite
and a full 128px scene.
"""

from __future__ import annotations

from collections.abc import Sequence
from statistics import median
from typing import Any

from PIL import Image as PILImage
from PIL import ImageChops


def lowest_opaque_row(img: PILImage.Image) -> int | None:
    """Bottom row of visible art (alpha > 8), or None when the frame is empty."""
    bbox = img.getchannel("A").point(lambda a: 255 if a > 8 else 0).getbbox()
    return None if bbox is None else bbox[3]


def changed_pixels(a: PILImage.Image, b: PILImage.Image) -> int:
    """Count pixels whose RGBA value differs between two same-size frames."""
    if a.size != b.size:
        raise ValueError(f"frames differ in size: {a.size} vs {b.size}")
    bands = ImageChops.difference(a.convert("RGBA"), b.convert("RGBA")).split()
    mask = bands[0]
    for band in bands[1:]:
        mask = ImageChops.lighter(mask, band)
    hist = mask.histogram()
    return sum(hist[1:])


def _transition(
    a: PILImage.Image,
    b: PILImage.Image,
    from_label: str,
    to_label: str,
    total: int,
    *,
    seam: bool,
) -> dict[str, Any]:
    changed = changed_pixels(a, b)
    low_a, low_b = lowest_opaque_row(a), lowest_opaque_row(b)
    ground_shift = None if low_a is None or low_b is None else low_b - low_a
    return {
        "from_frame": from_label,
        "to_frame": to_label,
        "changed_pixels": changed,
        "changed_percent": round(100.0 * changed / total, 2) if total else 0.0,
        "ground_shift": ground_shift,
        "seam": seam,
    }


def _seam_verdict(seam_delta: int, median_interior: float, max_interior: int) -> tuple[str, str]:
    """Return (verdict, note) from the seam delta and the interior transitions."""
    if seam_delta == 0 and max_interior == 0:
        return "static", "all frames are identical"
    if seam_delta == 0:
        return "duplicate", "the last frame matches frame 0; the loop pauses on that pose"
    if seam_delta <= max_interior:
        return (
            "clean",
            (
                f"the seam changes {seam_delta} px, within the interior range "
                f"(median {median_interior:g}, max {max_interior} px)"
            ),
        )
    return (
        "jump",
        (
            f"the seam changes {seam_delta} px, above the largest interior change "
            f"({max_interior} px); the loop visibly jumps"
        ),
    )


def loop_metrics(frames: Sequence[PILImage.Image], labels: Sequence[str]) -> dict[str, Any]:
    """Measure every transition of a frame loop, including the wrap-around seam.

    Returns {"seam", "transitions", "duplicate_frames", "issues"} ready to be
    used as a tool result payload. Labels name frames in the report.
    """
    count = len(frames)
    if count < 2:
        raise ValueError("A loop needs at least 2 frames.")
    if len(labels) != count:
        raise ValueError(f"Expected {count} frame labels, got {len(labels)}.")
    total = frames[0].width * frames[0].height
    transitions = [
        _transition(frames[i], frames[i + 1], labels[i], labels[i + 1], total, seam=False)
        for i in range(count - 1)
    ]
    transitions.append(_transition(frames[-1], frames[0], labels[-1], labels[0], total, seam=True))

    interior = [t["changed_pixels"] for t in transitions[:-1]]
    seam_delta = transitions[-1]["changed_pixels"]
    median_interior = float(median(interior))
    max_interior = max(interior)
    verdict, note = _seam_verdict(seam_delta, median_interior, max_interior)

    duplicate_frames = [
        f"{t['from_frame']} == {t['to_frame']}" for t in transitions if t["changed_pixels"] == 0
    ]
    issues: list[str] = []
    if verdict == "jump":
        issues.append(
            f"loop seam jumps: the last frame changes {seam_delta} px to return to "
            f"frame 0, more than the largest interior change ({max_interior} px). "
            "Adjust the last frame or add an in-between pose."
        )
    elif verdict == "duplicate":
        issues.append(
            f"the last frame is identical to frame 0 ({transitions[-1]['from_frame']} "
            f"== {transitions[-1]['to_frame']}), so the loop holds on that pose; drop "
            "the duplicate frame or move the last pose."
        )
    elif verdict == "static":
        issues.append("every frame is identical; animate something or use fewer frames.")
    interior_dupes = [t for t in transitions[:-1] if t["changed_pixels"] == 0]
    if interior_dupes:
        first = interior_dupes[0]
        issues.append(
            f"{len(interior_dupes)} adjacent frame pair(s) are identical "
            f"(e.g. {first['from_frame']} == {first['to_frame']}); fine for a "
            "deliberate hold, otherwise drop the duplicate."
        )
    if not issues:
        issues.append("none — the seam change matches the loop's normal frame-to-frame motion")

    return {
        "seam": {
            "verdict": verdict,
            "changed_pixels": seam_delta,
            "median_interior": round(median_interior, 2),
            "max_interior": max_interior,
            "note": note,
        },
        "transitions": transitions,
        "duplicate_frames": duplicate_frames,
        "issues": issues,
    }
