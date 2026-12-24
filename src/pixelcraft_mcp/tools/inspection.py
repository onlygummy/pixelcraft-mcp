"""Read-only tools that render or summarize a canvas."""

from __future__ import annotations

from fastmcp.utilities.types import Image

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.schemas import CanvasInfoResult, InfoInput, ViewCanvasResult, ViewInput
from pixelcraft_mcp.files import load_canvas
from pixelcraft_mcp.preview import auto_scale, gridded, image_result, png_bytes, preview_image, text_result
from pixelcraft_mcp.core.color import color_hex


@tool(
    "view_canvas",
    ViewInput,
    title="View Canvas",
    read_only=True,
    destructive=False,
    tags={"inspection"},
)
async def view_canvas(params: ViewInput) -> ViewCanvasResult:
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
        rendered = Image(data=png_bytes(gridded(img, scale)), format="png")
        return image_result(payload, summary, rendered)
    return image_result(payload, summary, preview_image(img, scale))


@tool(
    "canvas_info",
    InfoInput,
    title="Canvas Info",
    read_only=True,
    destructive=False,
    tags={"inspection"},
)
async def canvas_info(params: InfoInput) -> CanvasInfoResult:
    """Report a canvas's dimensions and color palette without rendering it.

    Returns JSON: {"canvas", "width", "height", "unique_colors",
    "has_transparency", "top_colors": [{"color", "count"}, ...]} with the up
    to 16 most-used colors (fully transparent pixels reported as
    'transparent'). On failure returns "Error: ...".
    """
    p, img, _ = load_canvas(params.path)
    colors = img.getcolors(maxcolors=img.width * img.height) or []
    colors.sort(key=lambda item: item[0], reverse=True)
    top = [
        {
            "color": "transparent" if rgba[3] == 0 else color_hex(rgba),
            "count": count,
        }
        for count, rgba in colors[:params.top_n]
    ]
    payload = {
        "canvas": str(p),
        "width": img.width,
        "height": img.height,
        "unique_colors": len(colors),
        "has_transparency": any(rgba[3] < 255 for _, rgba in colors),
        "top_colors": top,
    }
    return text_result(payload)
