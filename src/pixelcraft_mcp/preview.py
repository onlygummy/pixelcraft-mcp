"""Preview rendering and the tool result envelope.

MCP tools return JSON text, optionally followed by a rendered PNG. All image
formatting (nearest-neighbor upscale, coordinate grid, diff crop, filmstrip,
GIF frame conversion) lives here so tool modules stay about pixels.
"""

from __future__ import annotations

import io
import json
import math
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any

from fastmcp.tools import ToolResult
from fastmcp.utilities.types import Image
from PIL import Image as PILImage
from PIL import ImageChops, ImageDraw, ImageFont

from pixelcraft_mcp.constants import MAX_SCALE, VIEW_TARGET
from pixelcraft_mcp.review import review_canvas

_QUIET_RESULTS: ContextVar[bool] = ContextVar("pixelcraft_quiet_results", default=False)


@contextmanager
def quiet_results() -> Generator[None]:
    """Skip result envelopes for composite tools that discard sub-op results.

    Batch and finish_piece run existing tool bodies for their pixel edits but
    discard each operation's ToolResult, so JSON encoding, preview rendering,
    and the review/lint pass would all be wasted work.
    """
    token = _QUIET_RESULTS.set(True)
    try:
        yield
    finally:
        _QUIET_RESULTS.reset(token)


def error_detail(exc: Exception) -> str:
    """Failure message without the "Error: " prefix (batch reports use it)."""
    if isinstance(exc, (ValueError, FileNotFoundError)):
        return str(exc)
    return f"unexpected {type(exc).__name__}: {exc}"


def error_text(exc: Exception) -> str:
    """The documented failure string tool calls return instead of raising."""
    return f"Error: {error_detail(exc)}"


def error_result(exc: Exception) -> ToolResult:
    """Failure result: the documented "Error: ..." text, flagged with isError."""
    return ToolResult(content=error_text(exc), is_error=True)


def text_result(payload: dict) -> ToolResult:
    """JSON-only tool result: keep the JSON text and add structured_content."""
    if _QUIET_RESULTS.get():
        return ToolResult(content="")
    return ToolResult(
        content=json.dumps(payload, indent=2),
        structured_content=payload,
    )


def image_result(payload: dict, text: str, image: Image) -> ToolResult:
    """Text plus one rendered image, with the payload as structured_content."""
    if _QUIET_RESULTS.get():
        return ToolResult(content="")
    return ToolResult(
        content=[text, image.to_image_content()],
        structured_content=payload,
    )


def png_bytes(img: PILImage.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    return buf.getvalue()


def upscaled(img: PILImage.Image, scale: int) -> PILImage.Image:
    if scale <= 1:
        return img
    return img.resize((img.width * scale, img.height * scale), PILImage.Resampling.NEAREST)


def auto_scale(img: PILImage.Image) -> int:
    return max(1, VIEW_TARGET // max(img.width, img.height))


def preview_image(img: PILImage.Image, scale: int | None = None) -> Image:
    return Image(data=png_bytes(upscaled(img, scale or auto_scale(img))), format="png")


def gridded(img: PILImage.Image, scale: int) -> PILImage.Image:
    """Upscale and overlay gridlines + coordinate labels every 8 canvas pixels."""
    margin = 22
    scaled = upscaled(img, scale).convert("RGBA")
    out = PILImage.new("RGBA", (scaled.width + margin, scaled.height + margin), (24, 24, 30, 255))
    # checkerboard backdrop so transparency is visible under the art
    backdrop = PILImage.new("RGBA", scaled.size, (90, 90, 96, 255))
    bd = ImageDraw.Draw(backdrop)
    cell = max(4, scale // 2)
    for by in range(0, scaled.height, cell):
        for bx in range(0, scaled.width, cell):
            if (bx // cell + by // cell) % 2 == 0:
                bd.rectangle([bx, by, bx + cell - 1, by + cell - 1], fill=(112, 112, 118, 255))
    backdrop.alpha_composite(scaled)
    out.paste(backdrop, (margin, margin))
    overlay = PILImage.new("RGBA", out.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    font = ImageFont.load_default()
    if scale >= 4:
        for cx in range(img.width + 1):
            x = margin + cx * scale
            major = cx % 8 == 0
            draw.line(
                [(x, margin), (x, out.height - 1)],
                fill=(255, 255, 255, 90 if major else 36),
                width=1,
            )
        for cy in range(img.height + 1):
            y = margin + cy * scale
            major = cy % 8 == 0
            draw.line(
                [(margin, y), (out.width - 1, y)],
                fill=(255, 255, 255, 90 if major else 36),
                width=1,
            )
    for cx in range(0, img.width, 8):
        draw.text((margin + cx * scale + 2, 4), str(cx), fill=(220, 220, 230, 255), font=font)
    for cy in range(0, img.height, 8):
        draw.text((3, margin + cy * scale + 1), str(cy), fill=(220, 220, 230, 255), font=font)
    return PILImage.alpha_composite(out, overlay)


DIFF_PAD = 2
DIFF_FULL_FRACTION = 0.7  # a diff this large is not worth cropping
DIFF_VIEW_TARGET = 160  # diffs render small on purpose, that is the token saving


def changed_mask(before: PILImage.Image, after: PILImage.Image) -> PILImage.Image:
    """L mask, nonzero wherever any channel differs. getbbox() on RGBA looks
    only at alpha, so a color-only edit would otherwise read as no change."""
    bands = ImageChops.difference(before, after).split()
    mask = bands[0]
    for band in bands[1:]:
        mask = ImageChops.lighter(mask, band)
    return mask


def diff_view(
    img: PILImage.Image, before: PILImage.Image | None
) -> tuple[PILImage.Image, str] | None:
    """Crop to the region this operation changed, for a cheap preview.

    Returns (cropped_image, label), or None to fall back to a full preview
    (no snapshot, or the canvas was resized/re-created).
    """
    if before is None or before.size != img.size:
        return None
    bbox = changed_mask(before, img).getbbox()
    if bbox is None:
        return img.crop((0, 0, min(8, img.width), min(8, img.height))), "no pixels changed"
    x0 = max(0, bbox[0] - DIFF_PAD)
    y0 = max(0, bbox[1] - DIFF_PAD)
    x1 = min(img.width, bbox[2] + DIFF_PAD)
    y1 = min(img.height, bbox[3] + DIFF_PAD)
    if (x1 - x0) * (y1 - y0) > img.width * img.height * DIFF_FULL_FRACTION:
        return None
    return img.crop((x0, y0, x1, y1)), f"changed region ({x0},{y0})-({x1 - 1},{y1 - 1})"


def result(
    payload: dict,
    img: PILImage.Image,
    params: Any,
    before: PILImage.Image | None = None,
    *,
    review: bool = True,
) -> ToolResult:
    """Tool result envelope: JSON text, structured payload, optional preview image.

    `params` carries `preview` and `preview_diff`. preview_diff implies
    preview: with a `before` snapshot, only the changed region is rendered; a
    large or size-changing edit falls back to the whole canvas. Inside a
    quiet_results() block (batch/finish_piece sub-ops) the envelope is skipped.

    A compact quality review is attached when `review` is true and
    `params.review` is not false; pass `review=False` when the payload already
    reports on itself (the lint tool).
    """
    if _QUIET_RESULTS.get():
        return ToolResult(content="")
    if review and getattr(params, "review", True):
        report = review_canvas(img, getattr(params, "max_colors", 16))
        if report is not None:
            payload = {**payload, "review": report}
    want_preview = bool(getattr(params, "preview", False)) or bool(
        getattr(params, "preview_diff", False)
    )
    if want_preview and getattr(params, "preview_diff", False) and before is not None:
        diff = diff_view(img, before)
        if diff is not None:
            cropped, label = diff
            payload = {**payload, "preview": label}
            scale = max(1, min(16, DIFF_VIEW_TARGET // max(cropped.width, cropped.height)))
            return image_result(
                payload, json.dumps(payload, indent=2), preview_image(cropped, scale)
            )
    text = json.dumps(payload, indent=2)
    if want_preview:
        return image_result(payload, text, preview_image(img))
    return text_result(payload)


def filmstrip(
    frames: list[PILImage.Image],
    columns: int | None = None,
    scale: int | None = None,
) -> tuple[PILImage.Image, int, int]:
    """Lay same-size frames out on a neutral sheet. Returns (sheet, scale, columns)."""
    fw, fh = frames[0].size
    cols = min(columns or len(frames), len(frames))
    rows = math.ceil(len(frames) / cols)
    scale = scale or max(1, min(MAX_SCALE, 1024 // (cols * fw)))
    gap = 2
    cell_w, cell_h = fw * scale, fh * scale
    sheet = PILImage.new(
        "RGBA",
        (cols * cell_w + (cols - 1) * gap, rows * cell_h + (rows - 1) * gap),
        (64, 64, 64, 255),
    )
    for i, frame in enumerate(frames):
        cx = (i % cols) * (cell_w + gap)
        cy = (i // cols) * (cell_h + gap)
        sheet.alpha_composite(upscaled(frame, scale), (cx, cy))
    return sheet, scale, cols


def to_gif_frame(img: PILImage.Image) -> PILImage.Image:
    """Convert RGBA -> P-mode GIF frame, reserving palette index 255 for transparency."""
    p = img.convert("RGB").quantize(colors=255, method=PILImage.Quantize.MEDIANCUT)
    mask = img.getchannel("A").point(lambda a: 255 if a <= 128 else 0)
    p.paste(255, mask=mask)
    return p
