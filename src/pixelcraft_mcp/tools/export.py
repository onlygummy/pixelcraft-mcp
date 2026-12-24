"""Export canvases to PNG, GIF, and spritesheet files, and split sheets into frames."""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image as PILImage

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.constants import MAX_FRAMES
from pixelcraft_mcp.files import load_canvas, load_frames, resolve_canvas
from pixelcraft_mcp.preview import ToolResult, text_result, to_gif_frame, upscaled
from pixelcraft_mcp.schemas import (
    ExportGifInput,
    ExportGifResult,
    ExportPngInput,
    ExportPngResult,
    ExportSpritesheetInput,
    ExportSpritesheetResult,
    SliceSpritesheetInput,
    SliceSpritesheetResult,
)


@tool(
    "export_png",
    ExportPngInput,
    title="Export Scaled PNG",
    result=ExportPngResult,
    destructive=False,
    tags={"export"},
)
async def export_png(params: ExportPngInput) -> ToolResult:
    """Export a canvas as an upscaled PNG with crisp nearest-neighbor pixels.

    The source canvas is untouched; the export is written to out_path (parent
    directories are created). Use scale 1 for game-ready true-size assets and
    larger scales for display or sharing. Returns JSON {"source", "exported",
    "scale", "width", "height"}. On failure returns "Error: ...".
    """
    _, img, _ = load_canvas(params.path)
    out = resolve_canvas(params.out_path, must_exist=False)
    out.parent.mkdir(parents=True, exist_ok=True)
    scaled = upscaled(img, params.scale)
    scaled.save(out)
    return text_result(
        {
            "source": params.path,
            "exported": str(out),
            "scale": params.scale,
            "width": scaled.width,
            "height": scaled.height,
        }
    )


@tool(
    "export_gif",
    ExportGifInput,
    title="Export Animated GIF",
    result=ExportGifResult,
    destructive=False,
    tags={"export", "animation"},
)
async def export_gif(params: ExportGifInput) -> ToolResult:
    """Combine same-size canvas PNGs into a looping animated GIF.

    Frames play in the order given at duration_ms per frame (or per-frame
    durations_ms). ping_pong=true plays forward then backward for seamless
    bounce/idle loops. Transparency is preserved as GIF binary transparency
    (alpha <= 128 becomes transparent). Source canvases are untouched.
    Returns JSON {"exported", "frames", "frames_played", "scale", "width",
    "height"}. On failure returns "Error: ...".
    """
    out = resolve_canvas(params.out_path, suffix=".gif", must_exist=False)
    if params.durations_ms is not None:
        if len(params.durations_ms) != len(params.frame_paths):
            raise ValueError(
                f"durations_ms has {len(params.durations_ms)} entries but there are "
                f"{len(params.frame_paths)} frames; provide exactly one duration per frame."
            )
        if any(d < 20 or d > 5000 for d in params.durations_ms):
            raise ValueError("each entry in durations_ms must be between 20 and 5000 milliseconds.")
    frames = [upscaled(f, params.scale) for f in load_frames(params.frame_paths)]
    order = list(range(len(frames)))
    if params.ping_pong and len(frames) > 2:
        order += list(range(len(frames) - 2, 0, -1))
    per_frame = params.durations_ms or [params.duration_ms] * len(frames)
    gif_frames = [to_gif_frame(frames[i]) for i in order]
    out.parent.mkdir(parents=True, exist_ok=True)
    gif_frames[0].save(
        out,
        save_all=True,
        append_images=gif_frames[1:],
        duration=[per_frame[i] for i in order],
        loop=0,
        disposal=2,
        transparency=255,
    )
    return text_result(
        {
            "exported": str(out),
            "frames": len(frames),
            "frames_played": len(order),
            "scale": params.scale,
            "width": frames[0].width,
            "height": frames[0].height,
        }
    )


@tool(
    "export_spritesheet",
    ExportSpritesheetInput,
    title="Export Spritesheet",
    result=ExportSpritesheetResult,
    destructive=False,
    tags={"export", "animation"},
)
async def export_spritesheet(params: ExportSpritesheetInput) -> ToolResult:
    """Pack same-size canvas PNGs into a single spritesheet PNG grid.

    Frames are placed left-to-right, top-to-bottom, `columns` per row (all in
    one row if omitted), with no padding — ideal for game engines. Source
    canvases are untouched. Returns JSON {"exported", "frames", "columns",
    "rows", "frame_width", "frame_height", "width", "height"}. On failure
    returns "Error: ...".
    """
    out = resolve_canvas(params.out_path, must_exist=False)
    frames = load_frames(params.frame_paths)
    fw, fh = frames[0].size
    cols = min(params.columns or len(frames), len(frames))
    rows = math.ceil(len(frames) / cols)
    sheet = PILImage.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for i, frame in enumerate(frames):
        sheet.paste(frame, ((i % cols) * fw, (i // cols) * fh))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return text_result(
        {
            "exported": str(out),
            "frames": len(frames),
            "columns": cols,
            "rows": rows,
            "frame_width": fw,
            "frame_height": fh,
            "width": sheet.width,
            "height": sheet.height,
        }
    )


@tool(
    "slice_spritesheet",
    SliceSpritesheetInput,
    title="Slice Spritesheet",
    result=SliceSpritesheetResult,
    destructive=False,
    tags={"export", "animation"},
)
async def slice_spritesheet(params: SliceSpritesheetInput) -> ToolResult:
    """Split a spritesheet PNG into individual frame canvases — the way to
    bring existing game assets in for editing or re-animation.

    Tiles are read left-to-right, top-to-bottom on a strict frame_width x
    frame_height grid (partial tiles at the right/bottom edges are ignored)
    and written to out_dir as '<prefix>_f00.png', '<prefix>_f01.png', ....
    Fully transparent tiles are skipped unless skip_empty=false. Returns JSON
    {"source", "out_dir", "frames_written", "skipped_empty", "frame_paths"}.
    On failure returns "Error: ...".
    """
    _, sheet, _ = load_canvas(params.path)
    cols = sheet.width // params.frame_width
    rows = sheet.height // params.frame_height
    if cols == 0 or rows == 0:
        raise ValueError(
            f"frame size {params.frame_width}x{params.frame_height} is larger than "
            f"the {sheet.width}x{sheet.height} sheet."
        )
    if cols * rows > MAX_FRAMES:
        raise ValueError(
            f"{cols}x{rows} grid is {cols * rows} tiles (max {MAX_FRAMES}). "
            "Check the frame size — it is probably smaller than the sheet's real tiles."
        )
    out_dir = Path(params.out_dir).expanduser()
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    skipped = 0
    for row in range(rows):
        for col in range(cols):
            tile = sheet.crop(
                (
                    col * params.frame_width,
                    row * params.frame_height,
                    (col + 1) * params.frame_width,
                    (row + 1) * params.frame_height,
                )
            )
            if params.skip_empty and tile.getchannel("A").getbbox() is None:
                skipped += 1
                continue
            dest = out_dir / f"{params.prefix}_f{len(written):02d}.png"
            if dest.exists() and not params.overwrite:
                raise ValueError(
                    f"'{dest}' already exists. Pass overwrite=true to replace "
                    "existing frames, or use a different prefix/out_dir."
                )
            tile.save(dest)
            written.append(str(dest))
    if not written:
        raise ValueError("every tile in the sheet was fully transparent; nothing was written.")
    return text_result(
        {
            "source": params.path,
            "out_dir": str(out_dir),
            "frames_written": len(written),
            "skipped_empty": skipped,
            "frame_paths": written,
        }
    )
