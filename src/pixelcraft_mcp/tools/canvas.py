"""Canvas lifecycle and basic drawing primitives."""

from __future__ import annotations

from typing import Any

from PIL import Image as PILImage
from PIL import ImageDraw

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.core.color import color_hex, parse_color
from pixelcraft_mcp.files import (
    canvas_exists,
    canvas_pixels,
    load_canvas,
    resolve_output,
    save_canvas,
)
from pixelcraft_mcp.imageops import load_pixels
from pixelcraft_mcp.preview import ToolResult, result
from pixelcraft_mcp.projects import PROJECT_SUFFIX, is_project
from pixelcraft_mcp.schemas import (
    _TRANSPOSE,
    CreateCanvasInput,
    CreateCanvasResult,
    DrawEllipseInput,
    DrawEllipseResult,
    DrawLineInput,
    DrawLineResult,
    DrawPixelsInput,
    DrawPixelsResult,
    DrawRectInput,
    DrawRectResult,
    FloodFillInput,
    FloodFillResult,
    ReplaceColorInput,
    ReplaceColorResult,
    TransformCanvasResult,
    TransformInput,
)


@tool(
    "create_canvas",
    CreateCanvasInput,
    title="Create Pixel Canvas",
    result=CreateCanvasResult,
    destructive=False,
    idempotent=False,
    batch=True,
    tags={"drawing", "canvas"},
)
async def create_canvas(params: CreateCanvasInput) -> ToolResult:
    """Create a new pixel art master in a .pixelcraft project or a loose PNG.

    The canvas is true-size (one canvas pixel = one image pixel); keep sprites
    small (e.g. 16x16, 32x32, 64x64) and upscale later with export_png.
    Parent directories are created automatically. Refuses to replace an
    existing file unless overwrite=true. Recreating a project clears its
    prior recipe, rig, and animation. Use .pixelcraft for the new project
    or pass a .png path or legacy name for loose output. Spaces become '_' and the size is appended,
    e.g. name='my hero' at 32x32 gives 'my_hero_32x32.png'. Names never
    contain spaces; use underscores and include the size.

    Returns: JSON {"canvas", "width", "height", "background"}; plus a rendered
    image of the canvas when preview=true. On failure returns "Error: ...".
    """
    ext = PROJECT_SUFFIX if params.path and is_project(params.path) else ".png"
    p = resolve_output(
        params.path,
        params.name,
        source=None,
        tag=f"_{params.width}x{params.height}",
        ext=ext,
    )
    if canvas_exists(p) and not params.overwrite:
        raise ValueError(
            f"'{p}' already exists. Pass overwrite=true to replace it, or choose a different path."
        )
    bg = parse_color(params.background)
    img = PILImage.new("RGBA", (params.width, params.height), bg)
    p.parent.mkdir(parents=True, exist_ok=True)
    save_canvas(p, img, replace_project=True)
    payload = {
        "canvas": str(p),
        "width": params.width,
        "height": params.height,
        "background": color_hex(bg) if bg[3] else "transparent",
    }
    return result(payload, img, params)


@tool(
    "draw_pixels",
    DrawPixelsInput,
    title="Draw Pixels",
    result=DrawPixelsResult,
    batch=True,
    tags={"drawing"},
)
async def draw_pixels(params: DrawPixelsInput) -> ToolResult:
    """Set individual pixels on a canvas in one batch.

    Each point may carry its own color; points without one use the batch
    default `color`. Drawing 'transparent' erases pixels. Out-of-bounds points
    are skipped and counted, not fatal. Batch as many points per call as
    possible — one call per sprite region, not one call per pixel.

    Returns: JSON {"canvas", "pixels_drawn", "skipped_out_of_bounds"?}; plus a
    rendered image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    default = parse_color(params.color)
    cache: dict[str, tuple[int, int, int, int]] = {}
    px = load_pixels(img)
    drawn = skipped = 0
    for point in params.pixels:
        if point.x >= img.width or point.y >= img.height:
            skipped += 1
            continue
        if point.color is None:
            value = default
        else:
            value = cache.get(point.color)
            if value is None:
                value = parse_color(point.color)
                cache[point.color] = value
        px[point.x, point.y] = value
        drawn += 1
    if drawn == 0:
        raise ValueError(
            f"all {skipped} points fell outside the "
            f"{img.width}x{img.height} canvas. Coordinates are 0-indexed "
            f"from the top-left; the largest valid point is "
            f"({img.width - 1}, {img.height - 1})."
        )
    save_canvas(p, img)
    payload: dict[str, Any] = {"canvas": str(p), "pixels_drawn": drawn}
    if skipped:
        payload["skipped_out_of_bounds"] = skipped
    return result(payload, img, params, before)


@tool(
    "draw_line",
    DrawLineInput,
    title="Draw Line",
    result=DrawLineResult,
    batch=True,
    tags={"drawing"},
)
async def draw_line(params: DrawLineInput) -> ToolResult:
    """Draw a straight line between two points on a canvas.

    Endpoints may lie outside the canvas; the visible segment is drawn.
    Drawing 'transparent' erases. Returns JSON {"canvas", "line", "color"};
    plus a rendered image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    color = parse_color(params.color)
    draw = ImageDraw.Draw(img)
    draw.line(
        [(params.x0, params.y0), (params.x1, params.y1)],
        fill=color,
        width=params.thickness,
    )
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "line": f"({params.x0},{params.y0}) -> ({params.x1},{params.y1})",
        "color": color_hex(color),
    }
    return result(payload, img, params, before)


@tool(
    "draw_rect",
    DrawRectInput,
    title="Draw Rectangle",
    result=DrawRectResult,
    batch=True,
    tags={"drawing"},
)
async def draw_rect(params: DrawRectInput) -> ToolResult:
    """Draw a filled or outlined rectangle on a canvas.

    (x, y) is the top-left corner; width/height are in pixels. Drawing
    'transparent' erases the region. Returns JSON {"canvas", "rect", "color",
    "filled"}; plus a rendered image when preview=true. On failure returns
    "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    color = parse_color(params.color)
    draw = ImageDraw.Draw(img)
    box = [params.x, params.y, params.x + params.width - 1, params.y + params.height - 1]
    if params.filled:
        draw.rectangle(box, fill=color)
    else:
        draw.rectangle(box, outline=color, width=1)
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "rect": f"{params.width}x{params.height} at ({params.x},{params.y})",
        "color": color_hex(color),
        "filled": params.filled,
    }
    return result(payload, img, params, before)


@tool(
    "draw_ellipse",
    DrawEllipseInput,
    title="Draw Ellipse",
    result=DrawEllipseResult,
    batch=True,
    tags={"drawing"},
)
async def draw_ellipse(params: DrawEllipseInput) -> ToolResult:
    """Draw a filled or outlined ellipse inside a bounding box on a canvas.

    (x, y) is the bounding box's top-left corner; equal width and height give
    a circle. Drawing 'transparent' erases. Returns JSON {"canvas", "ellipse",
    "color", "filled"}; plus a rendered image when preview=true. On failure
    returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    color = parse_color(params.color)
    draw = ImageDraw.Draw(img)
    box = [params.x, params.y, params.x + params.width - 1, params.y + params.height - 1]
    if params.filled:
        draw.ellipse(box, fill=color)
    else:
        draw.ellipse(box, outline=color, width=1)
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "ellipse": f"{params.width}x{params.height} at ({params.x},{params.y})",
        "color": color_hex(color),
        "filled": params.filled,
    }
    return result(payload, img, params, before)


@tool(
    "flood_fill",
    FloodFillInput,
    title="Flood Fill",
    result=FloodFillResult,
    batch=True,
    tags={"drawing"},
)
async def flood_fill(params: FloodFillInput) -> ToolResult:
    """Flood-fill the contiguous region containing (x, y), like a paint bucket.

    Fills all connected pixels that exactly match the seed pixel's color.
    Returns JSON {"canvas", "seed", "color"}; plus a rendered image when
    preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    if params.x >= img.width or params.y >= img.height:
        raise ValueError(
            f"seed point ({params.x},{params.y}) is outside the {img.width}x{img.height} canvas."
        )
    color = parse_color(params.color)
    ImageDraw.floodfill(img, (params.x, params.y), color)
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "seed": f"({params.x},{params.y})",
        "color": color_hex(color),
    }
    return result(payload, img, params, before)


@tool(
    "replace_color",
    ReplaceColorInput,
    title="Replace Color",
    result=ReplaceColorResult,
    batch=True,
    tags={"drawing"},
)
async def replace_color(params: ReplaceColorInput) -> ToolResult:
    """Replace every pixel of one exact color with another across the canvas.

    Useful for palette swaps and recoloring sprites. Matching is exact RGBA.
    Returns JSON {"canvas", "find", "replace", "pixels_changed"}; plus a
    rendered image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    find = parse_color(params.find)
    replace = parse_color(params.replace)
    data = list(canvas_pixels(img))
    changed = data.count(find)
    if changed == 0:
        raise ValueError(
            f"no pixels of color {color_hex(find)} found on '{p.name}'. "
            "Use canvas_info to list the colors actually present."
        )
    img.putdata([replace if px == find else px for px in data])
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "find": color_hex(find),
        "replace": color_hex(replace),
        "pixels_changed": changed,
    }
    return result(payload, img, params, before)


@tool(
    "transform_canvas",
    TransformInput,
    title="Transform Canvas",
    result=TransformCanvasResult,
    idempotent=False,
    batch=True,
    tags={"canvas"},
)
async def transform_canvas(params: TransformInput) -> ToolResult:
    """Flip or rotate the entire canvas in place.

    Operations: flip_horizontal, flip_vertical, rotate_90_cw, rotate_90_ccw,
    rotate_180. 90-degree rotations swap the canvas dimensions. Returns JSON
    {"canvas", "operation", "width", "height"}; plus a rendered image when
    preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    img = img.transpose(_TRANSPOSE[params.operation])
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "operation": params.operation.value,
        "width": img.width,
        "height": img.height,
    }
    return result(payload, img, params, before)
