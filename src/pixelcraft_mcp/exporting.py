"""GIF and spritesheet writers shared by the export tools and render_motion.

Both the standalone export tools and render_motion's inline export write the
same bytes for the same frames, so the file-writing logic lives in one place.
"""

from __future__ import annotations

import math
from pathlib import Path

from PIL import Image as PILImage

from pixelcraft_mcp.preview import to_gif_frame, upscaled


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
    scaled = [upscaled(f, scale) for f in frames]
    order = list(range(len(scaled)))
    if ping_pong and len(scaled) > 2:
        order += list(range(len(scaled) - 2, 0, -1))
    per_frame = durations_ms or [duration_ms] * len(scaled)
    gif_frames = [to_gif_frame(scaled[i]) for i in order]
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
        "frames": len(scaled),
        "frames_played": len(order),
        "scale": scale,
        "width": scaled[0].width,
        "height": scaled[0].height,
    }


def write_spritesheet(
    frames: list[PILImage.Image],
    out: Path,
    *,
    columns: int | None = None,
) -> dict[str, object]:
    """Pack same-size frames into a grid PNG and return the export summary payload."""
    fw, fh = frames[0].size
    cols = min(columns or len(frames), len(frames))
    rows = math.ceil(len(frames) / cols)
    sheet = PILImage.new("RGBA", (fw * cols, fh * rows), (0, 0, 0, 0))
    for i, frame in enumerate(frames):
        sheet.paste(frame, ((i % cols) * fw, (i // cols) * fh))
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
