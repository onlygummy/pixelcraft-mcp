"""Read-only tools that render or summarize a canvas."""

from __future__ import annotations

import json
from pathlib import Path

from fastmcp.utilities.types import Image
from PIL import Image as PILImage

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.core.color import color_hex
from pixelcraft_mcp.core.grid import ascii_view as render_ascii_grid
from pixelcraft_mcp.files import load_canvas
from pixelcraft_mcp.imageops import color_counts
from pixelcraft_mcp.preview import (
    ToolResult,
    auto_scale,
    gridded,
    image_result,
    png_bytes,
    preview_image,
    text_result,
)
from pixelcraft_mcp.schemas import (
    AsciiRegion,
    CanvasInfoResult,
    InfoInput,
    InspectCanvasInput,
    InspectCanvasResult,
    ViewCanvasResult,
    ViewInput,
)


def ascii_region(img: PILImage.Image, region: AsciiRegion) -> str:
    w = region.width if region.width is not None else img.width - region.x
    h = region.height if region.height is not None else img.height - region.y
    if region.x + w > img.width or region.y + h > img.height or w < 1 or h < 1:
        raise ValueError(
            f"region {w}x{h} at ({region.x},{region.y}) exceeds the {img.width}x{img.height} canvas."
        )
    return render_ascii_grid(img, (region.x, region.y, w, h))


def _render_canvas(img: PILImage.Image, scale: int, grid: bool) -> Image:
    if grid:
        return Image(data=png_bytes(gridded(img, scale)), format="png")
    return preview_image(img, scale)


@tool(
    "view_canvas",
    ViewInput,
    title="View Canvas",
    result=ViewCanvasResult,
    read_only=True,
    destructive=False,
    tags={"inspection"},
)
async def view_canvas(params: ViewInput) -> ToolResult:
    """Render a canvas as an image so you can see its current state.

    Small canvases are upscaled with nearest-neighbor (crisp pixels) to about
    512px on the long edge unless an explicit scale is given. Use this after a
    series of edits to check your work. Returns a text summary plus the
    rendered image. On failure returns "Error: ...".
    """
    p, img, _ = load_canvas(params.path)
    scale = params.scale or auto_scale(img)
    payload = {
        "canvas": str(p),
        "width": img.width,
        "height": img.height,
        "scale": scale,
        "grid": params.grid,
    }
    summary = f"{p.name}: {img.width}x{img.height} canvas, shown at {scale}x"
    if params.grid:
        summary += " with an 8px coordinate grid"
    return image_result(payload, summary, _render_canvas(img, scale, params.grid))


@tool(
    "canvas_info",
    InfoInput,
    title="Canvas Info",
    result=CanvasInfoResult,
    read_only=True,
    destructive=False,
    tags={"inspection"},
)
async def canvas_info(params: InfoInput) -> ToolResult:
    """Report a canvas's dimensions and color palette without rendering it.

    Returns JSON: {"canvas", "width", "height", "unique_colors",
    "has_transparency", "top_colors": [{"color", "count"}, ...]} with the up
    to 16 most-used colors (fully transparent pixels reported as
    'transparent'). On failure returns "Error: ...".
    """
    p, img, _ = load_canvas(params.path)
    return text_result(_canvas_info(p, img, params.top_n))


def _canvas_info(path: Path, img: PILImage.Image, top_n: int) -> dict:
    colors = color_counts(img)
    colors.sort(key=lambda item: item[0], reverse=True)
    top = [
        {
            "color": "transparent" if rgba[3] == 0 else color_hex(rgba),
            "count": count,
        }
        for count, rgba in colors[:top_n]
    ]
    return {
        "canvas": str(path),
        "width": img.width,
        "height": img.height,
        "unique_colors": len(colors),
        "has_transparency": any(rgba[3] < 255 for _, rgba in colors),
        "top_colors": top,
    }


@tool(
    "inspect_canvas",
    InspectCanvasInput,
    title="Inspect Canvas",
    result=InspectCanvasResult,
    read_only=True,
    destructive=False,
    tags={"inspection"},
)
async def inspect_canvas(params: InspectCanvasInput) -> ToolResult:
    """Inspect one PNG with its dimensions, palette, and optional visual views.

    By default, returns the most-used colors and a nearest-neighbor PNG
    preview. Use grid=true for coordinate labels, image=false for text-only
    output, or ascii_region to include a character grid and color legend
    for precise pixel inspection.
    """
    path, img, _ = load_canvas(params.path)
    payload = _canvas_info(path, img, params.top_n)
    if params.ascii_region is not None:
        payload["ascii"] = ascii_region(img, params.ascii_region)
    if not params.image:
        return text_result(payload)
    scale = params.scale or auto_scale(img)
    payload.update(scale=scale, grid=params.grid)
    return image_result(
        payload, json.dumps(payload, indent=2), _render_canvas(img, scale, params.grid)
    )
