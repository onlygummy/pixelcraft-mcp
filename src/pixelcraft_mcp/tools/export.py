"""Export canvases to PNG, GIF, and spritesheet files, and split sheets into frames."""

from __future__ import annotations

from pathlib import Path

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.constants import MAX_FRAMES
from pixelcraft_mcp.exporting import write_gif, write_spritesheet
from pixelcraft_mcp.files import (
    check_output_path,
    load_animation_frames,
    load_canvas,
    project_path,
    resolve_output,
)
from pixelcraft_mcp.preview import ToolResult, text_result, upscaled
from pixelcraft_mcp.projects import check_frame_budget, project_manifest, write_project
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
    batch=True,
    tags={"export"},
)
async def export_png(params: ExportPngInput) -> ToolResult:
    """Export a canvas as an upscaled PNG with crisp nearest-neighbor pixels.

    The source canvas is untouched; the export is written to out_path (parent
    directories are created). Pass either out_path for an exact file or name
    for a friendly base name: spaces become '_' and '@<scale>x.png' is
    appended, e.g. name='my gem' at scale 8 gives 'my_gem@8x.png'. Omit both
    to derive the name from the source canvas: 'test_gem_16x16.png' at scale 8
    becomes 'test_gem@8x.png' beside it, which is the work folder root in the
    default layout. Use scale 1 for game-ready true-size
    assets and larger scales for display or sharing. Returns JSON {"source",
    "exported", "scale", "width", "height"}. On failure returns "Error: ...".
    """
    src_p, img, _ = load_canvas(params.path)
    out = resolve_output(
        params.out_path,
        params.name,
        source=src_p,
        tag=f"@{params.scale}x",
        ext=".png",
    )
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

    Pass project for embedded frames or frame_paths for loose PNGs.
    Project durations are used unless you override them. Frames play in
    the order given at duration_ms per frame (or per-frame
    durations_ms). ping_pong=true plays forward then backward for seamless
    bounce/idle loops. Transparency is preserved as GIF binary transparency
    (alpha <= 128 becomes transparent). Source canvases are untouched.
    Pass either out_path for an exact file or name for a friendly base name:
    spaces become '_' and '@<scale>x.gif' is appended; omit both to derive the
    name from the first frame. When frames live in the work folder's 'frames'
    subfolder, pass name or out_path for the work folder root so the GIF lands
    beside the master. Names never contain spaces: use underscores.
    Returns JSON {"exported", "frames", "frames_played", "scale", "width",
    "height"}. On failure returns "Error: ...".
    """
    frames, labels, durations = load_animation_frames(params.project, params.frame_paths)
    if len(frames) < 2:
        raise ValueError("GIF export requires at least two frames.")
    first = Path(params.project or labels[0]).expanduser()
    out = resolve_output(
        params.out_path,
        params.name,
        source=first,
        tag=f"@{params.scale}x",
        ext=".gif",
    )
    return text_result(
        write_gif(
            frames,
            out,
            duration_ms=params.duration_ms,
            durations_ms=(
                durations
                if params.durations_ms is None and "duration_ms" not in params.model_fields_set
                else params.durations_ms
            ),
            ping_pong=params.ping_pong,
            scale=params.scale,
        )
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

    Pass project for embedded frames or frame_paths for loose PNGs.
    Frames are placed left-to-right, top-to-bottom, `columns` per row (all in
    one row if omitted), with no padding — ideal for game engines. Source
    canvases are untouched. Pass either out_path for an exact file or name for
    a friendly base name: spaces become '_' and '_sheet.png' is appended; omit
    both to derive the name from the first frame. When frames live in the work
    folder's 'frames' subfolder, pass name or out_path for the work folder root
    so the sheet lands beside the master. Names never contain spaces: use
    underscores. Returns JSON {"exported", "frames", "columns", "rows",
    "frame_width", "frame_height", "width", "height"}. On failure returns
    "Error: ...".
    """
    frames, labels, _ = load_animation_frames(params.project, params.frame_paths)
    first = Path(params.project or labels[0]).expanduser()
    out = resolve_output(
        params.out_path,
        params.name,
        source=first,
        tag="_sheet",
        ext=".png",
    )
    return text_result(write_spritesheet(frames, out, columns=params.columns))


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

    Pass project to store tiles inside an existing .pixelcraft project or
    out_dir for legacy loose PNG output.
    Tiles are read left-to-right, top-to-bottom on a strict frame_width x
    frame_height grid (partial tiles at the right/bottom edges are ignored)
    and written to out_dir as '<prefix>_f00.png', '<prefix>_f01.png', ....
    When the user has not chosen a location, pass out_dir as the 'frames'
    subfolder beside the master canvas (or '<name>_frames' when one folder
    holds several pieces). Fully transparent tiles are skipped unless
    skip_empty=false. Returns JSON {"source", "out_dir", "frames_written",
    "skipped_empty", "frame_paths"}. On failure returns "Error: ...".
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
    if (params.project is None) == (params.out_dir is None):
        raise ValueError("Provide exactly one of project or legacy out_dir.")
    dest_project = (
        project_path(params.project, must_exist=True) if params.project is not None else None
    )
    out_dir = Path(params.out_dir).expanduser() if params.out_dir is not None else None
    if dest_project is not None:
        if project_manifest(dest_project).durations_ms and not params.overwrite:
            raise ValueError(
                "Project already has frames. Pass overwrite=true to replace the animation."
            )
        check_frame_budget((params.frame_width, params.frame_height), cols * rows)
    if out_dir is not None:
        check_output_path(out_dir)
        out_dir.mkdir(parents=True, exist_ok=True)
    written: list[str] = []
    frames = []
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
            if out_dir is None:
                frames.append(tile)
                continue
            dest = out_dir / f"{params.prefix}_f{len(written):02d}.png"
            if dest.exists() and not params.overwrite:
                raise ValueError(
                    f"'{dest}' already exists. Pass overwrite=true to replace "
                    "existing frames, or use a different prefix/out_dir."
                )
            tile.save(dest)
            written.append(str(dest))
    if not (written or frames):
        raise ValueError("every tile in the sheet was fully transparent; nothing was written.")
    if dest_project is not None:
        write_project(dest_project, frames=frames, durations_ms=[params.duration_ms] * len(frames))
        return text_result(
            {
                "source": params.path,
                "project": str(dest_project),
                "frames_written": len(frames),
                "skipped_empty": skipped,
                "frame_paths": [],
            }
        )
    return text_result(
        {
            "source": params.path,
            "out_dir": str(out_dir),
            "frames_written": len(written),
            "skipped_empty": skipped,
            "frame_paths": written,
        }
    )
