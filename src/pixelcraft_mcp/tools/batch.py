"""batch: run many drawing operations on one canvas in a single call."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from PIL import Image as PILImage

from pixelcraft_mcp.app import BATCH_OPS, tool
from pixelcraft_mcp.core.analysis import alignment, occupancy
from pixelcraft_mcp.files import canvas_session, load_canvas, project_path, resolve_canvas
from pixelcraft_mcp.imageops import shift_rgba
from pixelcraft_mcp.preview import (
    ToolResult,
    changed_mask,
    error_detail,
    quiet_results,
    result,
    text_result,
)
from pixelcraft_mcp.projects import read_project_frames, write_project
from pixelcraft_mcp.schemas import BatchInput, BatchOperation, BatchResult, FrameShift

_FRAME_OPERATIONS = {
    "apply_palette",
    "apply_spaa",
    "copy_region",
    "draw_curve",
    "draw_ellipse",
    "draw_gradient",
    "draw_line",
    "draw_pixels",
    "draw_polygon",
    "draw_rect",
    "draw_shape",
    "flood_fill",
    "lint",
    "mirror_canvas",
    "outline_sprite",
    "paint_grid",
    "replace_color",
    "shade_region",
    "shift_canvas",
    "style_report",
    "transform_canvas",
}


@tool(
    "batch",
    BatchInput,
    title="Batch Draw",
    result=BatchResult,
    idempotent=False,
    tags={"craft", "drawing"},
)
async def batch(params: BatchInput) -> ToolResult:
    """Run many drawing operations on one canvas in a single call.

    THE DEFAULT WAY TO DRAW. A finished piece is 20-30 operations; sending them
    one per call re-sends the whole conversation each time, so batching a stage
    (silhouette, flats, details) into one call is where the real token saving
    is. Operations run in order and share the batch's `path`, so you never
    repeat it. Set zero-based frame_index to edit an embedded frame in a
    .pixelcraft project. Frame operations keep its dimensions and cannot
    export files or edit another canvas.

    For an approved alignment plan, pass frame_shifts [{frame_index, dx, dy}]
    and project_revision from plan_frame_alignment instead of operations.
    All selected frames are saved together; a stale plan is rejected. The batch
    rejects any clipped visible pixels unless allow_clipping=true.

    Each entry is {"op": "<name>", "params": {...}} where <name> is a tool name:
    create_canvas, draw_pixels, draw_shape, draw_line, draw_rect, draw_ellipse,
    draw_polygon, draw_curve, draw_gradient, paint_grid, flood_fill,
    replace_color, shade_region, apply_palette, outline_sprite, apply_spaa,
    mirror_canvas, copy_region, shift_canvas, transform_canvas, resize_canvas,
    scale_canvas, lint, style_report, finish_piece, export_png. Omit 'path' and
    preview flags from params. When the canvas file does not exist yet,
    create_canvas must be the first operation; it lets one batch create, draw,
    finish, and export a whole piece in a single call.

    Example: [{"op": "draw_shape", "params": {"shape": "ellipse", "x": 4, "y": 4, "width": 24,
    "height": 24, "color": "#c22e2e"}}, {"op": "shade_region", "params":
    {"mode": "sphere", "light": "top_left"}}]

    The response is deliberately terse — a count, not a report per operation —
    and names only what failed. Returns JSON {"canvas", "ok", "pixels_changed",
    "failed"?, "review"?}; `review` is a compact lint summary (score, colors,
    issues, ready-to-run suggest ops) of the final canvas unless review=false.
    Plus a rendered image when preview=true or preview_diff=true (preview_diff
    implies preview and crops to what the whole batch changed). On failure returns "Error: ...".
    """
    if params.frame_shifts is not None:
        assert params.project_revision is not None
        return _apply_frame_shifts(
            project_path(params.path, must_exist=True),
            params.frame_shifts,
            params.project_revision,
            params.allow_clipping,
        )

    operations = params.operations
    assert operations is not None
    before = None
    if params.frame_index is None:
        path = resolve_canvas(params.path, must_exist=False)
        with canvas_session():
            if path.exists() or operations[0].op != "create_canvas":
                path, _, before = load_canvas(params.path)
            response, _, _ = await _draw(path, params, operations, before)
            return response

    path = project_path(params.path, must_exist=True)
    index = params.frame_index
    manifest, frames, revision = read_project_frames(path, [index])
    before = frames[index]
    with canvas_session(frame=(path, before)):
        response, final, changed = await _draw(
            path, params, operations, before, duration_ms=manifest.durations_ms[index]
        )
        if changed:
            write_project(path, frame_updates={index: final}, expected_revision=revision)
        return response


async def _draw(
    path: Path,
    params: BatchInput,
    operations: list[BatchOperation],
    before: PILImage.Image | None,
    *,
    duration_ms: int | None = None,
) -> tuple[ToolResult, PILImage.Image, bool]:
    registry = BATCH_OPS
    requested = {entry.op for entry in operations}
    unknown = sorted(requested - registry.keys())
    if unknown:
        raise ValueError(
            f"unknown operation(s) {', '.join(unknown)}. Available: {', '.join(sorted(registry))}."
        )
    if params.frame_index is not None and (unsupported := sorted(requested - _FRAME_OPERATIONS)):
        raise ValueError(f"Frame batches do not support: {', '.join(unsupported)}.")

    ok = 0
    failures: list[str] = []
    with quiet_results():
        for i, entry in enumerate(operations):
            model, fn = registry[entry.op]
            args = {k: v for k, v in entry.params.items() if k not in ("preview", "preview_diff")}
            args["path"] = str(path)
            try:
                parsed = model(**args)
            # Contract: a bad operation is reported in `failed`, never raised.
            except Exception as exc:  # noqa: BLE001
                failures.append(f"[{i}] {entry.op}: invalid params — {exc}")
                if params.stop_on_error:
                    break
                continue
            try:
                await fn(parsed)
                ok += 1
            # Contract: a failing operation is reported in `failed`, never raised.
            except Exception as exc:  # noqa: BLE001
                failures.append(f"[{i}] {entry.op}: {error_detail(exc)}")
                if params.stop_on_error:
                    break

    _, final, _ = load_canvas(str(path))
    payload: dict[str, Any] = {"canvas": str(path), "ok": ok}
    changed = True
    if before is not None and before.size == final.size:
        unchanged = changed_mask(before, final).histogram()[0]
        count = final.width * final.height - unchanged
        payload["pixels_changed"] = count
        changed = count > 0
    if params.frame_index is not None:
        payload.update(frame_index=params.frame_index, duration_ms=duration_ms)
    if failures:
        payload["failed"] = failures
    return result(payload, final, params, before), final, changed


def _apply_frame_shifts(
    path: Path, shifts: list[FrameShift], expected_token: str, allow_clipping: bool
) -> ToolResult:
    _, frames, revision = read_project_frames(
        path, [shift.frame_index for shift in shifts], expected_token=expected_token
    )
    applied = []
    updates = {}
    for shift in shifts:
        index, dx, dy = shift.frame_index, shift.dx, shift.dy
        frame = frames.pop(index)
        mask = occupancy(frame, 1)
        box = mask.getbbox()
        clipped = alignment(mask, box, dx, dy)["clipped_pixels"] if box is not None else 0
        if clipped and not allow_clipping:
            raise ValueError(
                f"Frame {index} would clip {clipped} visible pixel(s). "
                "Change the shift or pass allow_clipping=true. No frames were saved."
            )
        applied.append({"frame_index": index, "dx": dx, "dy": dy, "clipped_pixels": clipped})
        if dx or dy:
            updates[index] = shift_rgba(frame, dx, dy)
    if updates:
        write_project(path, frame_updates=updates, expected_revision=revision)
    return text_result({"canvas": str(path), "ok": len(shifts), "frame_shifts": applied})
