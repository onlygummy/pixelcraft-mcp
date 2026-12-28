"""GIF and spritesheet writers shared by the export tools and render_motion.

Both the standalone export tools and render_motion's inline export write the
same bytes for the same frames, so the file-writing logic lives in one place.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image as PILImage

from pixelcraft_mcp.constants import check_animation_pixels
from pixelcraft_mcp.preview import to_gif_frame, upscaled


def check_gif_size(frame_size: tuple[int, int], count: int, scale: int, ping_pong: bool) -> None:
    width, height = frame_size
    played = 2 * count - 2 if ping_pong and count > 2 else count
    check_animation_pixels(width * height * scale * scale * played)


def spritesheet_layout(
    frame_size: tuple[int, int], count: int, columns: int | None, scale: int
) -> tuple[int, int, int, int]:
    fw, fh = frame_size
    cols = min(columns or count, count)
    rows = math.ceil(count / cols)
    fw, fh = fw * scale, fh * scale
    check_animation_pixels(fw * fh * cols * rows)
    return fw, fh, cols, rows


def write_gif(
    frames: list[PILImage.Image],
    out: Path,
    *,
    duration_ms: int = 100,
    durations_ms: list[int] | None = None,
    ping_pong: bool = False,
    scale: int = 1,
) -> dict[str, object]:
    """Write a looping GIF and return the export summary payload."""
    if durations_ms is not None:
        if len(durations_ms) != len(frames):
            raise ValueError(
                f"durations_ms has {len(durations_ms)} entries but there are "
                f"{len(frames)} frames; provide exactly one duration per frame."
            )
        if any(d < 20 or d > 5000 for d in durations_ms):
            raise ValueError("each entry in durations_ms must be between 20 and 5000 milliseconds.")
    check_gif_size(frames[0].size, len(frames), scale, ping_pong)
    order = list(range(len(frames)))
    if ping_pong and len(frames) > 2:
        order += list(range(len(frames) - 2, 0, -1))
    per_frame = durations_ms or [duration_ms] * len(frames)
    indexed = [to_gif_frame(upscaled(frame, scale)) for frame in frames]
    gif_frames = [indexed[i] for i in order]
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
    return {
        "exported": str(out),
        "frames": len(frames),
        "frames_played": len(order),
        "scale": scale,
        "width": indexed[0].width,
        "height": indexed[0].height,
    }


def write_spritesheet(
    frames: list[PILImage.Image],
    out: Path,
    *,
    columns: int | None = None,
    scale: int = 1,
) -> dict[str, object]:
    """Pack same-size frames into a grid PNG and return the export summary payload."""
    fw, fh, cols, rows = spritesheet_layout(frames[0].size, len(frames), columns, scale)
    sheet = PILImage.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for i, frame in enumerate(frames):
        sheet.paste(upscaled(frame, scale), ((i % cols) * fw, (i // cols) * fh))
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    return {
        "exported": str(out),
        "frames": len(frames),
        "columns": cols,
        "rows": rows,
        "frame_width": fw,
        "frame_height": fh,
        "width": sheet.width,
        "height": sheet.height,
    }
