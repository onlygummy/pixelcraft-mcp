"""batch: run many drawing operations on one canvas in a single call."""

from __future__ import annotations

from typing import Any

from PIL import Image as PILImage

from pixelcraft_mcp.app import BATCH_OPS, tool
from pixelcraft_mcp.files import canvas_pixels, canvas_session, load_canvas, resolve_canvas
from pixelcraft_mcp.preview import (
    ToolResult,
    changed_mask,
    error_detail,
    quiet_results,
    result,
)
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
    path = resolve_canvas(params.path, must_exist=False)
    with canvas_session():
        before: PILImage.Image | None = None
        if path.exists() or params.operations[0].op != "create_canvas":
            # load_canvas raises the standard not-found error with its create_canvas hint.
            p, _, before = load_canvas(params.path)
        else:
            # A fresh piece: create_canvas builds the file, so there is no before snapshot yet.
            p = path
        registry = BATCH_OPS

        unknown = sorted({o.op for o in params.operations} - registry.keys())
        if unknown:
            raise ValueError(
                f"unknown operation(s) {', '.join(unknown)}. Available: {', '.join(sorted(registry))}."
            )

        ok = 0
        failures: list[str] = []
        with quiet_results():
            for i, entry in enumerate(params.operations):
                model, fn = registry[entry.op]
                args = {
                    k: v for k, v in entry.params.items() if k not in ("preview", "preview_diff")
                }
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
        if before is not None and before.size == final.size:
            changed = sum(1 for v in canvas_pixels(changed_mask(before, final)) if v)

        payload: dict[str, Any] = {"canvas": str(p), "ok": ok}
        if changed >= 0:
            payload["pixels_changed"] = changed
        if failures:
            payload["failed"] = failures
        return result(payload, final, params, before)
