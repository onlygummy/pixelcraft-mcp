"""Schemas for rigging and motion tools."""

from __future__ import annotations

from enum import StrEnum
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp import rig
from pixelcraft_mcp.constants import MAX_DIM, MAX_FRAMES, MAX_SCALE
from pixelcraft_mcp.schemas.base import ResultModel
from pixelcraft_mcp.schemas.frames import LoopMetrics


class PartAnchor(StrEnum):
    BOTTOM = "bottom"
    CENTER = "center"
    TOP = "top"


class RigPart(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(
        ...,
        min_length=1,
        description="Part name. Use head/torso/arm_back/arm_front/leg_back/leg_front "
        "to make the built-in motions work with no extra wiring.",
    )
    x: int = Field(..., ge=0, description="Box left edge in the source canvas")
    y: int = Field(..., ge=0, description="Box top edge in the source canvas")
    width: int = Field(..., ge=1, le=MAX_DIM, description="Box width in pixels")
    height: int = Field(..., ge=1, le=MAX_DIM, description="Box height in pixels")
    at_x: int | None = Field(
        default=None,
        description="Where this part lands in the frame; defaults to x. Set at_x/at_y when "
        "the sprite is drawn as a parts sheet with limbs laid out separately — "
        "that is the only way two parts can overlap in the frame, which a true "
        "side view needs. May be negative.",
    )
    at_y: int | None = Field(default=None, description="Frame Y for this part; defaults to y")
    z: int = Field(
        default=0,
        description="Draw order, low first. Give the torso a higher z than the back "
        "limbs and overlap the hip/shoulder so moving limbs never open a gap.",
    )
    anchor: PartAnchor = Field(
        default=PartAnchor.BOTTOM,
        description="Which edge stays put when the part squashes or rotates. "
        "'bottom' keeps feet planted; use 'center' for heads and floating props.",
    )
    pivot_x: int | None = Field(
        default=None,
        ge=0,
        description="Joint X the part swings about, box-local (0 = box's left pixel). "
        "Defaults to the box's center column.",
    )
    pivot_y: int | None = Field(
        default=None,
        ge=0,
        description="Joint Y, box-local. Defaults to 0 (top row) — where a limb hangs "
        "from: hip, shoulder, knee, elbow. Set it to the bottom row for a "
        "head that should nod about the neck.",
    )
    parent: str | None = Field(
        default=None,
        description="Part this one hangs from. A child's joint follows its parent's "
        "swing: give shin_front parent='leg_front' and the shin rides the "
        "thigh while bending at the knee. Leave the child's at_x/at_y unset "
        "and its pivot snaps onto the parent's bottom row, under the parent's "
        "pivot — the usual knee/elbow placement, no coordinates needed.",
    )


class DefineRigInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    rig_path: str = Field(
        ...,
        description="Where to save the rig; must end in .json. In the default work folder, "
        "save it as '<work folder>/<name>_rig.json' beside the master canvas.",
    )
    source: str = Field(..., description="The drawn sprite this rig describes; a .png canvas path")
    parts: list[RigPart] = Field(
        ...,
        min_length=1,
        max_length=rig.MAX_PARTS,
        description=f"Boxes naming each movable piece of the sprite (1-{rig.MAX_PARTS}). "
        "Together they should cover every drawn pixel — anything outside "
        "every box is dropped from every rendered frame.",
    )
    frame_width: int | None = Field(
        default=None,
        ge=1,
        le=MAX_DIM,
        description="Rendered frame width; defaults to the source canvas width. Set it when "
        "the source is a parts sheet whose empty space should not end up in frames.",
    )
    frame_height: int | None = Field(
        default=None,
        ge=1,
        le=MAX_DIM,
        description="Rendered frame height; defaults to the source height",
    )
    notes: str | None = Field(default=None, description="Free-text note stored with the rig")
    overwrite: bool = Field(default=False, description="Replace the rig file if it already exists")
    preview: bool = Field(
        default=True,
        description="Return the sprite with labelled part boxes drawn over it, and any "
        "uncovered art flagged in magenta. Keep this on — a wrong box is "
        "invisible in JSON and obvious in the picture.",
    )
    scale: int | None = Field(
        default=None, ge=1, le=64, description="Preview scale; omit to auto-fit to ~512px"
    )


class MotionExportKind(StrEnum):
    GIF = "gif"
    SPRITESHEET = "spritesheet"


class RenderMotionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    rig_path: str = Field(..., description="Rig JSON describing the sprite's parts")
    out_dir: str = Field(
        ...,
        description="Directory to write frame PNGs into (created if missing). When the user has "
        "not chosen a location, use a 'frames' subfolder beside the master canvas (or "
        "'<name>_frames' when one folder holds several pieces).",
    )
    motion: str | None = Field(
        default=None,
        description=f"Built-in motion to play: {', '.join(rig.MOTION_NAMES)}. "
        "See motions for what each one does.",
    )
    custom: dict | None = Field(
        default=None,
        description="Inline motion, as {part_name: {channel: [[t, value], ...]}} with t in "
        "[0, 1) — the loop closes on its own, so never add a key at t=1. "
        "Channels: angle (degrees about the part's pivot; positive swings a "
        "hanging limb's end toward +x), dx, dy, squash (interpolated; offsets "
        "round to whole pixels); flip, rot, visible, use (held until the next "
        "key). Use '*' as a part name to drive every part not named "
        "individually. Merges over `motion` when both are given, so you can "
        "tweak one limb of a preset. A full object from motions "
        "({'parts': ..., 'ground': ..., 'lift': ...}) is accepted too.",
    )
    ground_lock: bool | None = Field(
        default=None,
        description="Keep the lowest pixel of every frame on the rest pose's floor line, "
        "so planted feet never sink or float and the body bob falls out of "
        "the leg angles. Omit to use the motion's default (on for walk/run). "
        "Turn off for scenes and flying things.",
    )
    frames: int | None = Field(
        default=None,
        ge=2,
        le=MAX_FRAMES,
        description="Frames in the loop; omit to use the preset's natural count "
        "(8 for walk/run, 4 for idle/bob). More frames means smoother, not better — "
        "8-12 is the pixel-art norm.",
    )
    source: str | None = Field(
        default=None, description="Override the source canvas recorded in the rig"
    )
    prefix: str = Field(
        default="frame",
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Frames are written as '<prefix>_f00.png', '<prefix>_f01.png', ...",
    )
    overwrite: bool = Field(default=False, description="Replace existing frame files")
    preview: bool = Field(
        default=True, description="Return the rendered frames as one filmstrip image"
    )
    columns: int | None = Field(default=None, ge=1, description="Filmstrip frames per row")
    export: MotionExportKind | None = Field(
        default=None,
        description="Also write the rendered frames to a file in this call: 'gif' for a "
        "looping animation, or 'spritesheet' for a grid PNG. Omit to only write the "
        "frame PNGs.",
    )
    export_path: str | None = Field(
        default=None,
        description="Destination for the export; omit for '<out_dir>/<prefix>.gif' (or .png). "
        "Must end in .gif for export='gif' and .png for export='spritesheet'. When frames go in "
        "the work folder's 'frames' subfolder, point export_path at the work folder root "
        "(for example '<work folder>/<name>@<scale>x.gif') so the export stays out of 'frames'.",
    )
    duration_ms: int = Field(
        default=100,
        ge=20,
        le=5000,
        description="GIF only: time per frame in milliseconds (100-125 reads as walking speed)",
    )
    ping_pong: bool = Field(
        default=False,
        description="GIF only: play frames forward then backward for bounce/idle loops",
    )
    export_scale: int = Field(
        default=1,
        ge=1,
        le=MAX_SCALE,
        description="Export upscale factor (nearest-neighbor); 1 keeps true pixel size",
    )
    sheet_columns: int | None = Field(
        default=None,
        ge=1,
        description="Spritesheet only: frames per row; omit to lay out all frames in one row",
    )


class MotionsInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(
        default=None,
        description="Motion to inspect in full; omit to list them all with notes",
    )


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class DefineRigResult(ResultModel):
    rig: str
    source: str
    frame_size: str
    parts: list[str]
    uncovered_pixels: int | None = None
    warning: str | None = None


class RenderMotionResult(ResultModel):
    rig: str
    source: str
    motion: str
    frames: int
    frame_size: str
    ground_lock: bool
    out_dir: str
    frame_paths: list[str]
    next: str
    loop: LoopMetrics | None = None
    unused_motion_parts: str | None = None
    preview: str | None = None
    exported: str | None = None
    export_kind: str | None = None


class MotionSummary(ResultModel):
    name: str
    frames: int
    notes: str
    drives: list[str]


class MotionsResult(ResultModel):
    motions: list[MotionSummary] | None = None
    part_names: list[str] | None = None
    tip: str | None = None
    name: str | None = None
    frames: int | None = None
    ground: bool | None = None
    lift: Any | None = None
    notes: str | None = None
    parts: dict[str, dict[str, Any]] | None = None
