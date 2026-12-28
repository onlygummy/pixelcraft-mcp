"""Canvas surgery and animation helpers: copy, shift, scale, onion-skin, filmstrip."""

from __future__ import annotations

import json
from pathlib import Path

from fastmcp.utilities.types import Image
from PIL import Image as PILImage
from PIL import ImageChops

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.constants import MAX_FILMSTRIP_FRAMES
from pixelcraft_mcp.core import motion
from pixelcraft_mcp.core.color import color_hex, outline_color, parse_color
from pixelcraft_mcp.files import (
    canvas_pixels,
    load_animation_frames,
    load_canvas,
    load_frames,
    resolve_canvas,
    save_canvas,
)
from pixelcraft_mcp.imageops import dilate, ghost, load_mask_pixels, load_pixels
from pixelcraft_mcp.preview import (
    ToolResult,
    auto_scale,
    filmstrip,
    image_result,
    png_bytes,
    preview_image,
    result,
    text_result,
)
from pixelcraft_mcp.schemas import (
    _ANCHOR_FRACTIONS,
    ApplyPaletteInput,
    ApplyPaletteResult,
    CheckLoopInput,
    CheckLoopResult,
    CopyRegionInput,
    CopyRegionResult,
    DuplicateCanvasInput,
    DuplicateCanvasResult,
    OnionViewInput,
    OnionViewResult,
    OutlineInput,
    OutlineMode,
    OutlineSpriteResult,
    PasteMode,
    ResizeCanvasInput,
    ResizeCanvasResult,
    ScaleCanvasInput,
    ScaleCanvasResult,
    ShiftCanvasInput,
    ShiftCanvasResult,
    ViewFramesInput,
    ViewFramesResult,
)


@tool(
    "duplicate_canvas",
    DuplicateCanvasInput,
    title="Duplicate Canvas",
    result=DuplicateCanvasResult,
    destructive=False,
    idempotent=False,
    tags={"canvas", "animation"},
)
async def duplicate_canvas(params: DuplicateCanvasInput) -> ToolResult:
    """Copy a canvas to a new file — the standard way to start the next
    animation frame from the current one, then edit only what moves.

    Refuses to replace an existing file unless overwrite=true. Returns JSON
    {"source", "canvas", "width", "height"}. On failure returns "Error: ...".
    """
    _, img, _ = load_canvas(params.path)
    dest = resolve_canvas(params.dest_path, must_exist=False)
    if dest.exists() and not params.overwrite:
        raise ValueError(f"'{dest}' already exists. Pass overwrite=true to replace it.")
    dest.parent.mkdir(parents=True, exist_ok=True)
    img.save(dest)
    return text_result(
        {
            "source": params.path,
            "canvas": str(dest),
            "width": img.width,
            "height": img.height,
        }
    )


@tool(
    "copy_region",
    CopyRegionInput,
    title="Copy Region",
    result=CopyRegionResult,
    batch=True,
    tags={"canvas"},
)
async def copy_region(params: CopyRegionInput) -> ToolResult:
    """Copy a rectangular region from one canvas onto another (or within the
    same canvas) — for moving limbs between frames, stamping repeated parts,
    or compositing a sprite onto a background.

    mode='over' (default) respects transparency like layering; mode='replace'
    overwrites the destination rect including alpha. Destination coordinates
    may be negative or overhang; the region clips to the destination canvas.
    Returns JSON {"source", "canvas", "region", "pasted_at", "mode"}; plus a
    rendered image of the destination when preview=true. On failure returns
    "Error: ...".
    """
    src_p, src, src_before = load_canvas(params.path)
    if params.x + params.width > src.width or params.y + params.height > src.height:
        raise ValueError(
            f"region {params.width}x{params.height} at ({params.x},{params.y}) "
            f"exceeds the {src.width}x{src.height} source canvas."
        )
    region = src.crop((params.x, params.y, params.x + params.width, params.y + params.height))

    if params.dest_path is None or resolve_canvas(params.dest_path, must_exist=False) == src_p:
        dest_p, dest, dest_before = src_p, src, src_before
    else:
        dest_p, dest, dest_before = load_canvas(params.dest_path)

    dx, dy = params.dest_x, params.dest_y
    left_clip = max(0, -dx)
    top_clip = max(0, -dy)
    right = min(region.width, dest.width - dx)
    bottom = min(region.height, dest.height - dy)
    if left_clip >= right or top_clip >= bottom:
        raise ValueError(
            f"the region lands entirely outside the {dest.width}x{dest.height} destination canvas."
        )
    region = region.crop((left_clip, top_clip, right, bottom))
    at = (dx + left_clip, dy + top_clip)
    if params.mode == PasteMode.OVER:
        dest.alpha_composite(region, at)
    else:
        dest.paste(region, at)
    save_canvas(dest_p, dest)
    payload = {
        "source": str(src_p),
        "canvas": str(dest_p),
        "region": f"{params.width}x{params.height} from ({params.x},{params.y})",
        "pasted_at": f"({at[0]},{at[1]})",
        "mode": params.mode.value,
    }
    return result(payload, dest, params, dest_before)


@tool(
    "shift_canvas",
    ShiftCanvasInput,
    title="Shift Canvas",
    result=ShiftCanvasResult,
    idempotent=False,
    batch=True,
    tags={"canvas"},
)
async def shift_canvas(params: ShiftCanvasInput) -> ToolResult:
    """Shift the whole canvas by (dx, dy) pixels — quick motion between
    animation frames (bobbing, jumping, sliding).

    Without wrap, pixels shifted past the edge are lost and vacated space is
    transparent; with wrap=true they re-enter from the opposite edge (good for
    scrolling backgrounds). Returns JSON {"canvas", "shift", "wrap"}; plus a
    rendered image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    if params.wrap:
        img = ImageChops.offset(img, params.dx, params.dy)
    else:
        shifted = PILImage.new("RGBA", img.size, (0, 0, 0, 0))
        shifted.paste(img, (params.dx, params.dy))
        img = shifted
    save_canvas(p, img)
    payload = {"canvas": str(p), "shift": f"({params.dx},{params.dy})", "wrap": params.wrap}
    return result(payload, img, params, before)


@tool(
    "resize_canvas",
    ResizeCanvasInput,
    title="Resize Canvas Bounds",
    result=ResizeCanvasResult,
    idempotent=False,
    batch=True,
    tags={"canvas"},
)
async def resize_canvas(params: ResizeCanvasInput) -> ToolResult:
    """Change the canvas bounds without scaling the art — grow the canvas
    (new space is transparent) or crop it, with the existing art held at the
    chosen anchor.

    Pixel sizes are unchanged; use scale_canvas to actually rescale art.
    Example: after squashing a sprite, resize back to the original height with
    anchor='bottom' to keep it grounded. Returns JSON {"canvas", "width",
    "height", "anchor"}; plus a rendered image when preview=true. On failure
    returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    fx, fy = _ANCHOR_FRACTIONS[params.anchor]
    offset = (round((params.width - img.width) * fx), round((params.height - img.height) * fy))
    resized = PILImage.new("RGBA", (params.width, params.height), (0, 0, 0, 0))
    resized.paste(img, offset)
    save_canvas(p, resized)
    payload = {
        "canvas": str(p),
        "width": params.width,
        "height": params.height,
        "anchor": params.anchor.value,
    }
    return result(payload, resized, params, before)


@tool(
    "scale_canvas",
    ScaleCanvasInput,
    title="Scale Canvas Art",
    result=ScaleCanvasResult,
    idempotent=False,
    batch=True,
    tags={"canvas"},
)
async def scale_canvas(params: ScaleCanvasInput) -> ToolResult:
    """Rescale the canvas and its art to new dimensions with nearest-neighbor
    sampling (no blurring).

    Integer multiples or divisors keep pixels perfectly crisp; other ratios
    will distort — useful deliberately for squash-and-stretch animation
    frames. Returns JSON {"canvas", "width", "height"}; plus a rendered image
    when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    scaled = img.resize((params.width, params.height), PILImage.Resampling.NEAREST)
    save_canvas(p, scaled)
    payload = {"canvas": str(p), "width": scaled.width, "height": scaled.height}
    return result(payload, scaled, params, before)


@tool(
    "apply_palette",
    ApplyPaletteInput,
    title="Apply Palette",
    result=ApplyPaletteResult,
    batch=True,
    tags={"craft", "drawing"},
)
async def apply_palette(params: ApplyPaletteInput) -> ToolResult:
    """Snap every opaque pixel to the nearest color in a given palette —
    enforce a consistent game palette across sprites or clean up stray colors.

    Nearest match is by RGB distance; each pixel's alpha is preserved and
    fully transparent pixels are untouched. Returns JSON {"canvas",
    "palette_size", "pixels_changed"}; plus a rendered image when
    preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    palette = [parse_color(c)[:3] for c in params.palette]

    def nearest(rgb: tuple[int, int, int]) -> tuple[int, int, int]:
        return min(
            palette,
            key=lambda c: (c[0] - rgb[0]) ** 2 + (c[1] - rgb[1]) ** 2 + (c[2] - rgb[2]) ** 2,
        )

    mapping: dict[tuple[int, int, int], tuple[int, int, int]] = {}
    data = list(canvas_pixels(img))
    out = []
    changed = 0
    for px in data:
        if px[3] == 0:
            out.append(px)
            continue
        rgb = px[:3]
        new = mapping.get(rgb)
        if new is None:
            new = nearest(rgb)
            mapping[rgb] = new
        if new != rgb:
            changed += 1
        out.append((new[0], new[1], new[2], px[3]))
    img.putdata(out)
    save_canvas(p, img)
    payload = {"canvas": str(p), "palette_size": len(palette), "pixels_changed": changed}
    return result(payload, img, params, before)


@tool(
    "outline_sprite",
    OutlineInput,
    title="Outline Sprite",
    result=OutlineSpriteResult,
    batch=True,
    tags={"craft", "drawing"},
)
async def outline_sprite(params: OutlineInput) -> ToolResult:
    """Draw a 1px outline around all opaque art on the canvas — the classic
    finishing pass that makes sprites pop against any background.

    The outline occupies transparent pixels adjacent to the art; the art
    itself is untouched. mode='solid' uses `color`; mode='selective' derives
    each outline pixel from the art it touches (darker, cooler — the "sel-out"
    style). If the sprite touches the canvas edge, grow the canvas first with
    resize_canvas so the outline has room. Returns JSON {"canvas",
    "mode", "pixels_outlined"}; plus a rendered image when preview=true.
    On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    color = parse_color(params.color)
    mask = img.getchannel("A").point(lambda a: 255 if a > 0 else 0)
    ring = ImageChops.subtract(dilate(mask, params.corners), mask)
    outlined = sum(1 for v in canvas_pixels(ring) if v)
    if outlined == 0:
        raise ValueError(
            "nothing to outline — the canvas is either empty or fully opaque. "
            "Outlines are drawn on transparent pixels next to opaque art."
        )
    if params.mode == OutlineMode.SELECTIVE:
        px = load_pixels(img)
        ring_px = load_mask_pixels(ring)
        present = {c[:3] for c in canvas_pixels(img) if c[3]}
        cache: dict[tuple[int, int, int], tuple[int, int, int]] = {}
        for y in range(img.height):
            for x in range(img.width):
                if not ring_px[x, y]:
                    continue
                neighbors = [
                    px[nx, ny][:3]
                    for nx, ny in (
                        (x - 1, y),
                        (x + 1, y),
                        (x, y - 1),
                        (x, y + 1),
                        (x - 1, y - 1),
                        (x + 1, y - 1),
                        (x - 1, y + 1),
                        (x + 1, y + 1),
                    )
                    if 0 <= nx < img.width and 0 <= ny < img.height and px[nx, ny][3] > 0
                ]
                if not neighbors:
                    continue
                src = max(set(neighbors), key=neighbors.count)
                dark = cache.get(src)
                if dark is None:
                    dark = outline_color(src, present | set(cache.values()))
                    cache[src] = dark
                px[x, y] = (*dark, 255)
    else:
        img.paste(color, mask=ring)
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "mode": params.mode.value,
        "pixels_outlined": outlined,
    }
    if params.mode == OutlineMode.SOLID:
        payload["color"] = color_hex(color)
    return result(payload, img, params, before)


@tool(
    "onion_view",
    OnionViewInput,
    title="Onion-Skin View",
    result=OnionViewResult,
    read_only=True,
    destructive=False,
    tags={"animation", "inspection"},
)
async def onion_view(params: OnionViewInput) -> ToolResult:
    """Render the current frame over faded ghosts of up to 3 earlier frames —
    onion-skinning, the standard way to judge motion between animation frames.

    List previous_paths most-recent first; ghosts fade with distance (35%,
    20%, 12% opacity). Pass a tint color to show ghosts as silhouettes when
    frame colors overlap too much. Nothing is written to disk. Returns a text
    summary plus the rendered image. On failure returns "Error: ...".
    """
    frames = load_frames([params.path, *params.previous_paths])
    current, ghosts = frames[0], frames[1:]
    tint = parse_color(params.tint) if params.tint else None
    opacities = [0.35, 0.20, 0.12]
    composite = PILImage.new("RGBA", current.size, (0, 0, 0, 0))
    for frame, opacity in reversed(list(zip(ghosts, opacities, strict=False))):
        composite.alpha_composite(ghost(frame, opacity, tint))
    composite.alpha_composite(current)
    scale = params.scale or auto_scale(composite)
    payload = {
        "canvas": params.path,
        "previous_paths": list(params.previous_paths),
        "ghosts": len(ghosts),
        "scale": scale,
    }
    summary = (
        f"{Path(params.path).name} over {len(ghosts)} ghost frame(s) "
        f"({', '.join(Path(fp).name for fp in params.previous_paths)}), shown at {scale}x"
    )
    return image_result(payload, summary, preview_image(composite, scale))


@tool(
    "view_frames",
    ViewFramesInput,
    title="View Frames Filmstrip",
    result=ViewFramesResult,
    read_only=True,
    destructive=False,
    tags={"animation", "inspection"},
)
async def view_frames(params: ViewFramesInput) -> ToolResult:
    """Render several same-size canvases side by side as one filmstrip image —
    review a whole animation or sprite set at a glance.

    Frames are laid out left-to-right, top-to-bottom on a neutral gray
    backdrop with thin separators, in the order given. Nothing is written to
    disk. Returns a text summary naming each frame position plus the rendered
    image. On failure returns "Error: ...".
    """
    frames, labels, _ = load_animation_frames(
        params.project, params.frame_paths, max_frames=MAX_FILMSTRIP_FRAMES
    )
    sheet, scale, cols = filmstrip(frames, params.columns, params.scale)
    payload = {
        "frame_paths": params.frame_paths or [],
        "frames": len(frames),
        "scale": scale,
        "columns": cols,
    }
    order = " | ".join(f"{i + 1}: {Path(fp).name}" for i, fp in enumerate(labels))
    summary = f"{len(frames)} frames at {scale}x, {cols} per row — {order}"
    return image_result(payload, summary, Image(data=png_bytes(sheet), format="png"))


@tool(
    "check_loop",
    CheckLoopInput,
    title="Check Animation Loop",
    result=CheckLoopResult,
    read_only=True,
    destructive=False,
    tags={"animation", "inspection"},
)
async def check_loop(params: CheckLoopInput) -> ToolResult:
    """Measure a frame sequence as a loop: per-frame changed pixels, ground
    shift, and whether the seam (last frame back to frame 0) reads as a jump.

    Works on hand-drawn frames as well as render_motion output. The seam
    verdict compares the last-to-first pixel change against the loop's own
    frame-to-frame changes, so no threshold is needed: 'clean' means the seam
    moves no more than a normal step, 'jump' means it moves more, 'duplicate'
    means the last frame matches frame 0, and 'static' means every frame is
    identical. Each entry in transitions gives changed_pixels, changed_percent,
    ground_shift (lowest-pixel row change), and a seam flag for the wrap.
    Returns JSON {"frames", "frame_size", "loop"}; plus a filmstrip image when
    preview=true. On failure returns "Error: ...".
    """
    frames, labels, _ = load_animation_frames(params.project, params.frame_paths)
    if len(frames) < 2:
        raise ValueError("Loop inspection requires at least two frames.")
    labels = [Path(fp).name for fp in labels]
    payload: dict = {
        "frames": len(frames),
        "frame_size": f"{frames[0].width}x{frames[0].height}",
        "loop": motion.loop_metrics(frames, labels),
    }
    if not params.preview:
        return text_result(payload)
    sheet, scale, _ = filmstrip(frames, params.columns)
    payload["preview"] = f"{len(frames)} frames at {scale}x"
    return image_result(
        payload,
        json.dumps(payload, indent=2),
        Image(data=png_bytes(sheet), format="png"),
    )
