"""Read-only comparison and frame alignment tools."""

from __future__ import annotations

from PIL import Image

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.constants import MAX_DIM
from pixelcraft_mcp.core.analysis import alignment, bounds, compare, occupancy
from pixelcraft_mcp.files import load_canvas, project_path
from pixelcraft_mcp.preview import ToolResult, text_result
from pixelcraft_mcp.projects import project_revision_token, read_animation_snapshot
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
    visible pixels clipped by each proposed shift. Pass project for embedded
    frames or frame_paths for loose PNGs. Pass the returned project_revision
    to batch along with approved frame_shifts. This tool only reads the project.
    """
    target_x, target_y = params.target_x, params.target_y
    frames = []
    project = project_path(params.project, must_exist=True) if params.project is not None else None
    if project is not None:
        images, revision = read_animation_snapshot(project)
        sources = ((project, img, None) for img in images)
    else:
        sources = (load_canvas(path) for path in params.frame_paths or [])
    for index, (path, img, _) in enumerate(sources):
        frame: dict[str, str | int] = {"canvas": str(path)}
        if project is not None:
            frame["frame_index"] = index
        check_analysis_size(img)
        mask = occupancy(img, params.alpha_min)
        box = mask.getbbox()
        if box is None:
            frames.append(
                {
                    **frame,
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
                **frame,
                "bounds": bounds(box),
                **alignment(visible, visible_box, dx, target_y - y),
            }
        )
    payload = {
        "anchor": params.anchor,
        "target_x": target_x,
        "target_y": target_y,
        "frames": frames,
    }
    if project is not None:
        payload["project"] = str(project)
        payload["project_revision"] = project_revision_token(revision)
    return text_result(payload)
