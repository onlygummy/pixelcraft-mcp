"""Read-only comparison and frame alignment tools."""

from __future__ import annotations

from PIL import Image

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.constants import MAX_DIM
from pixelcraft_mcp.core.analysis import alignment, bounds, compare, occupancy
from pixelcraft_mcp.files import load_canvas
from pixelcraft_mcp.preview import ToolResult, text_result
from pixelcraft_mcp.schemas import (
    CompareCanvasInput,
    CompareCanvasResult,
    PlanFrameAlignmentInput,
    PlanFrameAlignmentResult,
)


def check_analysis_size(img: Image.Image) -> None:
    if max(img.size) > MAX_DIM:
        raise ValueError(f"pixel analysis supports canvases up to {MAX_DIM}x{MAX_DIM}.")


@tool(
    "compare_canvas",
    CompareCanvasInput,
    title="Compare Canvas",
    result=CompareCanvasResult,
    read_only=True,
    destructive=False,
    tags={"inspection"},
)
async def compare_canvas(params: CompareCanvasInput) -> ToolResult:
    """Compare two PNGs pixel by pixel and locate what changed after an edit.

    Returns the changed bounds, added/removed/modified counts, and sample
    coordinates. Supply expected_region to count changes outside the intended
    edit rectangle. Fully transparent pixels compare equal regardless of RGB.
    """
    before_path, before, _ = load_canvas(params.before)
    after_path, after, _ = load_canvas(params.after)
    check_analysis_size(before)
    check_analysis_size(after)
    if region := params.expected_region:
        box = (region.x, region.y, region.x + region.width, region.y + region.height)
    else:
        box = (0, 0, *before.size)
    report = compare(before, after, box, params.sample_limit)
    return text_result({"before": str(before_path), "after": str(after_path), **report})


@tool(
    "plan_frame_alignment",
    PlanFrameAlignmentInput,
    title="Plan Frame Alignment",
    result=PlanFrameAlignmentResult,
    read_only=True,
    destructive=False,
    tags={"animation", "inspection"},
)
async def plan_frame_alignment(params: PlanFrameAlignmentInput) -> ToolResult:
    """Calculate integer shift_canvas offsets that align sprites across frames.

    Ground aligns the bottom occupied row; center aligns both centered axes.
    Integer centers round toward the top or left. Targets default to the first
    nonblank frame. Override target_x or target_y for an explicit pixel
    coordinate. Blank frames have null offsets. Report the exact count of
    visible pixels clipped by each proposed shift. This tool only reads PNGs.
    """
    target_x, target_y = params.target_x, params.target_y
    frames = []
    for frame_path in params.frame_paths:
        path, img, _ = load_canvas(frame_path)
        check_analysis_size(img)
        mask = occupancy(img, params.alpha_min)
        box = mask.getbbox()
        if box is None:
            frames.append(
                {
                    "canvas": str(path),
                    "bounds": None,
                    "dx": None,
                    "dy": None,
                    "clipped_pixels": None,
                }
            )
            continue
        left, top, right, bottom = box
        x = (left + right - 1) // 2
        y = bottom - 1 if params.anchor == "ground" else (top + bottom - 1) // 2
        if target_x is None and params.anchor == "center":
            target_x = x
        if target_y is None:
            target_y = y
        dx = target_x - x if target_x is not None else 0
        # The threshold controls the anchor; shifting clips all nontransparent pixels.
        visible = occupancy(img, 1) if params.alpha_min != 1 else mask
        visible_box = visible.getbbox()
        assert visible_box is not None
        frames.append(
            {
                "canvas": str(path),
                "bounds": bounds(box),
                **alignment(visible, visible_box, dx, target_y - y),
            }
        )
    return text_result(
        {"anchor": params.anchor, "target_x": target_x, "target_y": target_y, "frames": frames}
    )
