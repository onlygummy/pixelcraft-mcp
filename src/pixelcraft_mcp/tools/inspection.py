"""Read-only tools that render or summarize a canvas."""

from __future__ import annotations

import json
from pathlib import Path

from fastmcp.utilities.types import Image
from PIL import Image as PILImage

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.constants import check_animation_pixels
from pixelcraft_mcp.core import analysis
from pixelcraft_mcp.core.color import color_hex
from pixelcraft_mcp.core.grid import ascii_view as render_ascii_grid
from pixelcraft_mcp.files import load_canvas, project_path
from pixelcraft_mcp.imageops import color_counts
from pixelcraft_mcp.preview import (
    GRID_MARGIN,
    ToolResult,
    auto_scale,
    gridded,
    image_result,
    png_bytes,
    preview_image,
    text_result,
)
from pixelcraft_mcp.projects import is_project, read_project, read_project_frames
from pixelcraft_mcp.schemas import (
    AsciiRegion,
    CanvasInfoResult,
    InfoInput,
    InspectCanvasInput,
    InspectCanvasResult,
    ViewCanvasResult,
    ViewInput,
)
from pixelcraft_mcp.tools.analysis import check_analysis_size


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
    """Inspect a master or embedded frame with dimensions, palette, and optional views.

    Pass a .pixelcraft path and zero-based frame_index to inspect a frame
    and get its duration. Omit frame_index to inspect the master.

    By default, returns the most-used colors and a nearest-neighbor PNG
    preview. Use grid=true for coordinate labels, image=false for text-only
    output, or ascii_region to include a character grid and color legend.

    Optional measurements include connected components, sprites separated by
    transparent gutters, weak color contrast along shared edges, opposing
    tile seams, and mirror symmetry. Use tile_preview for a 3x3 tiling.
    """
    manifest = None
    if params.frame_index is not None:
        path = project_path(params.path, must_exist=True)
        manifest, frames, _ = read_project_frames(path, [params.frame_index])
        img = frames[params.frame_index]
    elif is_project(params.path):
        path = project_path(params.path, must_exist=True)
        manifest, img = read_project(path)
    else:
        path, img, _ = load_canvas(params.path)
    if (
        params.components
        or params.sheet_regions
        or params.edge_contrast
        or params.tile_seams
        or params.tile_preview
        or params.symmetry_axis
    ):
        check_analysis_size(img)
    payload = _canvas_info(path, img, params.top_n)
    if manifest is not None:
        if params.frame_index is not None:
            payload.update(
                frame_index=params.frame_index,
                duration_ms=manifest.durations_ms[params.frame_index],
            )
        payload["project"] = {
            "version": manifest.version,
            "recipe": manifest.recipe,
            "has_rig": manifest.rig is not None,
            "frames": len(manifest.durations_ms),
        }
    if params.ascii_region is not None:
        payload["ascii"] = ascii_region(img, params.ascii_region)
    if params.components or params.sheet_regions:
        mask = analysis.occupancy(img, params.alpha_min)
        if params.components:
            payload["components"] = analysis.components(mask, params.detail_limit)
        if params.sheet_regions:
            payload["sheet_regions"] = analysis.sheet_regions(mask, params.detail_limit)
    if params.edge_contrast:
        payload["edge_contrast"] = analysis.edge_contrast(img, params.detail_limit)
    if params.tile_seams or params.tile_preview:
        payload["tile_seams"] = analysis.tile_seams(img, params.detail_limit)
    if params.symmetry_axis:
        payload["symmetry"] = analysis.symmetry(img, params.symmetry_axis, params.detail_limit)
    if not params.image:
        return text_result(payload)
    if params.tile_preview:
        repeated = PILImage.new("RGBA", (img.width * 3, img.height * 3))
        for row in range(3):
            for column in range(3):
                repeated.paste(img, (column * img.width, row * img.height))
        # Tiling uses automatic display scale and omits the coordinate grid.
        scale = auto_scale(repeated)
        payload.update(tile_preview=True, scale=scale, grid=False)
        return image_result(payload, json.dumps(payload, indent=2), preview_image(repeated, scale))
    scale = params.scale or auto_scale(img)
    if params.frame_index is not None:
        margin = GRID_MARGIN if params.grid else 0
        check_animation_pixels((img.width * scale + margin) * (img.height * scale + margin))
    payload.update(scale=scale, grid=params.grid)
    return image_result(
        payload, json.dumps(payload, indent=2), _render_canvas(img, scale, params.grid)
    )
