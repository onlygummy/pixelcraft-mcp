"""batch: run many drawing operations on one canvas in a single call."""

from __future__ import annotations

from typing import Any

from pixelcraft_mcp.app import BATCH_OPS, tool
from pixelcraft_mcp.files import canvas_pixels, load_canvas
from pixelcraft_mcp.preview import ToolResult, changed_mask, error_detail, result
from pixelcraft_mcp.schemas import BatchInput, BatchResult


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
    repeat it.

    Each entry is {"op": "<name>", "params": {...}} where <name> is a tool name:
    draw_pixels, draw_line, draw_rect, draw_ellipse,
    draw_polygon, draw_curve, draw_gradient, paint_grid, flood_fill,
    replace_color, shade_region, apply_palette, outline_sprite, apply_spaa,
    mirror_canvas, copy_region, shift_canvas, transform_canvas, resize_canvas,
    scale_canvas, lint. Omit 'path' and preview flags from params.

    Example: [{"op": "draw_ellipse", "params": {"x": 4, "y": 4, "width": 24,
    "height": 24, "color": "#c22e2e"}}, {"op": "shade_region", "params":
    {"mode": "sphere", "light": "top_left"}}]

    The response is deliberately terse — a count, not a report per operation —
    and names only what failed. Returns JSON {"canvas", "ok", "pixels_changed",
    "failed"?}; plus a rendered image when preview=true (preview_diff crops to
    what the whole batch changed). On failure returns "Error: ...".
    """
    p, _, before = load_canvas(params.path)
    registry = BATCH_OPS

    unknown = sorted({o.op for o in params.operations} - registry.keys())
    if unknown:
        raise ValueError(
            f"unknown operation(s) {', '.join(unknown)}. Available: {', '.join(sorted(registry))}."
        )

    ok = 0
    failures: list[str] = []
    for i, entry in enumerate(params.operations):
        model, fn = registry[entry.op]
        args = {k: v for k, v in entry.params.items() if k not in ("preview", "preview_diff")}
        args["path"] = str(p)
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

    _, final, _ = load_canvas(params.path)
    changed = -1
    if before.size == final.size:
        changed = sum(1 for v in canvas_pixels(changed_mask(before, final)) if v)

    payload: dict[str, Any] = {"canvas": str(p), "ok": ok}
    if changed >= 0:
        payload["pixels_changed"] = changed
    if failures:
        payload["failed"] = failures
    return result(payload, final, params, before)
