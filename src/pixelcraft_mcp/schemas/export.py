"""Schemas for PNG, GIF, and spritesheet export tools."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_DIM, MAX_FRAMES, MAX_SCALE
from pixelcraft_mcp.schemas.base import ResultModel


class ExportPngInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Source canvas path ending in .png")
    out_path: str | None = Field(
        default=None,
        description="Exact destination path ending in .png. Pass either out_path or name; omit "
        "both to derive '<name>@<scale>x.png' beside the source canvas (the work folder root "
        "in the default layout).",
    )
    name: str | None = Field(
        default=None,
        description="Friendly base name for the export: spaces become '_' and '@<scale>x.png' "
        "is appended, e.g. 'my gem' at scale 8 gives 'my_gem@8x.png'.",
    )
    scale: int = Field(default=8, ge=1, le=MAX_SCALE, description="Nearest-neighbor upscale factor")


class ExportGifInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    frame_paths: list[str] = Field(
        ...,
        min_length=2,
        max_length=MAX_FRAMES,
        description="Canvas PNGs to use as animation frames, in order. All must be the same size.",
    )
    out_path: str | None = Field(
        default=None,
        description="Exact destination path ending in .gif. Pass either out_path or name; omit "
        "both to derive '<name>@<scale>x.gif' beside the first frame. When frames live in the "
        "work folder's 'frames' subfolder, pass name or out_path for the work folder root so "
        "the GIF lands beside the master.",
    )
    name: str | None = Field(
        default=None,
        description="Friendly base name for the GIF: spaces become '_' and '@<scale>x.gif' is "
        "appended, e.g. 'walk cycle' at scale 1 gives 'walk_cycle@1x.gif'.",
    )
    duration_ms: int = Field(
        default=100, ge=20, le=5000, description="Time per frame in milliseconds"
    )
    durations_ms: list[int] | None = Field(
        default=None,
        description="Per-frame durations in ms, one per entry in frame_paths; overrides duration_ms",
    )
    ping_pong: bool = Field(
        default=False,
        description="Play frames forward then backward (1,2,3,2 loop) — good for idle/bounce cycles",
    )
    scale: int = Field(default=1, ge=1, le=MAX_SCALE, description="Nearest-neighbor upscale factor")


class ExportSpritesheetInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    frame_paths: list[str] = Field(
        ...,
        min_length=1,
        max_length=MAX_FRAMES,
        description="Canvas PNGs to pack, in order. All must be the same size.",
    )
    out_path: str | None = Field(
        default=None,
        description="Exact destination path ending in .png. Pass either out_path or name; omit "
        "both to derive '<name>_sheet.png' beside the first frame. When frames live in the "
        "work folder's 'frames' subfolder, pass name or out_path for the work folder root so "
        "the sheet lands beside the master.",
    )
    name: str | None = Field(
        default=None,
        description="Friendly base name for the sheet: spaces become '_' and '_sheet.png' is "
        "appended, e.g. 'walk cycle' gives 'walk_cycle_sheet.png'.",
    )
    columns: int | None = Field(
        default=None,
        ge=1,
        description="Frames per row; omit to lay out all frames in a single row",
    )


class SliceSpritesheetInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Spritesheet PNG to slice")
    frame_width: int = Field(..., ge=1, le=MAX_DIM, description="Width of each frame in pixels")
    frame_height: int = Field(..., ge=1, le=MAX_DIM, description="Height of each frame in pixels")
    out_dir: str = Field(
        ...,
        description="Directory to write frame PNGs into (created if missing). When the user has "
        "not chosen a location, use a 'frames' subfolder beside the master canvas (or "
        "'<name>_frames' when one folder holds several pieces).",
    )
    prefix: str = Field(
        default="frame",
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Output filename prefix; frames are written as '<prefix>_f00.png', '<prefix>_f01.png', ...",
    )
    skip_empty: bool = Field(default=True, description="Skip fully transparent tiles")
    overwrite: bool = Field(default=False, description="Replace existing frame files")


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class ExportPngResult(ResultModel):
    source: str
    exported: str
    scale: int
    width: int
    height: int


class ExportGifResult(ResultModel):
    exported: str
    frames: int
    frames_played: int
    scale: int
    width: int
    height: int


class ExportSpritesheetResult(ResultModel):
    exported: str
    frames: int
    columns: int
    rows: int
    frame_width: int
    frame_height: int
    width: int
    height: int


class SliceSpritesheetResult(ResultModel):
    source: str
    out_dir: str
    frames_written: int
    skipped_empty: int
    frame_paths: list[str]
