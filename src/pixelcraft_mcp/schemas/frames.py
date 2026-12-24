"""Schemas for canvas surgery and animation frame tools."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_DIM, MAX_FRAMES, MAX_SCALE
from pixelcraft_mcp.schemas.base import CanvasOp, CanvasResult, PreviewCanvasResult, ResultModel


class DuplicateCanvasInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Source canvas path ending in .png")
    dest_path: str = Field(..., description="Destination path ending in .png")
    overwrite: bool = Field(
        default=False, description="Replace the destination if it already exists"
    )


class PasteMode(StrEnum):
    REPLACE = "replace"
    OVER = "over"


class CopyRegionInput(CanvasOp):
    x: int = Field(..., ge=0, description="Source region left edge X")
    y: int = Field(..., ge=0, description="Source region top edge Y")
    width: int = Field(..., ge=1, description="Region width in pixels")
    height: int = Field(..., ge=1, description="Region height in pixels")
    dest_path: str | None = Field(
        default=None, description="Destination canvas; omit to copy within the source canvas"
    )
    dest_x: int = Field(
        ..., description="Destination X for the region's top-left (may be negative; clips)"
    )
    dest_y: int = Field(
        ..., description="Destination Y for the region's top-left (may be negative; clips)"
    )
    mode: PasteMode = Field(
        default=PasteMode.OVER,
        description="'over' composites respecting transparency; 'replace' overwrites the rect including alpha",
    )


class ShiftCanvasInput(CanvasOp):
    dx: int = Field(
        ..., ge=-MAX_DIM, le=MAX_DIM, description="Horizontal shift in pixels (positive = right)"
    )
    dy: int = Field(
        ..., ge=-MAX_DIM, le=MAX_DIM, description="Vertical shift in pixels (positive = down)"
    )
    wrap: bool = Field(
        default=False, description="Wrap pixels around edges instead of shifting them off-canvas"
    )


class Anchor(StrEnum):
    TOP_LEFT = "top_left"
    TOP = "top"
    TOP_RIGHT = "top_right"
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM = "bottom"
    BOTTOM_RIGHT = "bottom_right"


_ANCHOR_FRACTIONS = {
    Anchor.TOP_LEFT: (0.0, 0.0),
    Anchor.TOP: (0.5, 0.0),
    Anchor.TOP_RIGHT: (1.0, 0.0),
    Anchor.LEFT: (0.0, 0.5),
    Anchor.CENTER: (0.5, 0.5),
    Anchor.RIGHT: (1.0, 0.5),
    Anchor.BOTTOM_LEFT: (0.0, 1.0),
    Anchor.BOTTOM: (0.5, 1.0),
    Anchor.BOTTOM_RIGHT: (1.0, 1.0),
}


class ResizeCanvasInput(CanvasOp):
    width: int = Field(..., ge=1, le=MAX_DIM, description=f"New canvas width (1-{MAX_DIM})")
    height: int = Field(..., ge=1, le=MAX_DIM, description=f"New canvas height (1-{MAX_DIM})")
    anchor: Anchor = Field(
        default=Anchor.CENTER,
        description="Where the existing art sits in the new bounds (e.g. 'bottom' keeps feet planted)",
    )


class ScaleCanvasInput(CanvasOp):
    width: int = Field(..., ge=1, le=MAX_DIM, description=f"New width (1-{MAX_DIM})")
    height: int = Field(..., ge=1, le=MAX_DIM, description=f"New height (1-{MAX_DIM})")


class ApplyPaletteInput(CanvasOp):
    palette: list[str] = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Allowed colors (hex or CSS names); every opaque pixel snaps to the nearest one",
    )


class OutlineMode(StrEnum):
    SOLID = "solid"
    SELECTIVE = "selective"


class OutlineInput(CanvasOp):
    color: str = Field(default="#000000", description="Outline color (used by mode='solid')")
    corners: bool = Field(
        default=False,
        description="Also outline diagonal (8-neighbor) contact — thicker, rounder result",
    )
    mode: OutlineMode = Field(
        default=OutlineMode.SOLID,
        description="'solid' uses one color; 'selective' colors each outline pixel a "
        "darkened, cooled version of the art it touches (softer, pro look)",
    )


class OnionViewInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Current frame canvas path ending in .png")
    previous_paths: list[str] = Field(
        ...,
        min_length=1,
        max_length=3,
        description="Earlier frames, most recent first; drawn as fading ghosts under the current frame",
    )
    tint: str | None = Field(
        default=None,
        description="Optional color for ghost silhouettes (e.g. '#ff00ff'); omit to show dimmed originals",
    )
    scale: int | None = Field(
        default=None,
        ge=1,
        le=64,
        description="Display scale; omit to auto-fit to ~512px",
    )


class ViewFramesInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    frame_paths: list[str] = Field(
        ...,
        min_length=1,
        max_length=64,
        description="Same-size canvas PNGs to lay out as a filmstrip, in order",
    )
    columns: int | None = Field(
        default=None, ge=1, description="Frames per row; omit for a single row"
    )
    scale: int | None = Field(
        default=None,
        ge=1,
        le=MAX_SCALE,
        description="Display scale; omit to auto-fit the strip to ~1024px wide",
    )


class CheckLoopInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    frame_paths: list[str] = Field(
        ...,
        min_length=2,
        max_length=MAX_FRAMES,
        description="Same-size canvas PNGs forming one loop, in playback order",
    )
    columns: int | None = Field(default=None, ge=1, description="Filmstrip frames per row")
    preview: bool = Field(default=False, description="Return the frames as one filmstrip image")


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class DuplicateCanvasResult(CanvasResult):
    source: str
    width: int
    height: int


class CopyRegionResult(PreviewCanvasResult):
    source: str
    region: str
    pasted_at: str
    mode: str


class ShiftCanvasResult(PreviewCanvasResult):
    shift: str
    wrap: bool


class ResizeCanvasResult(PreviewCanvasResult):
    width: int
    height: int
    anchor: str


class ScaleCanvasResult(PreviewCanvasResult):
    width: int
    height: int


class ApplyPaletteResult(PreviewCanvasResult):
    palette_size: int
    pixels_changed: int


class OutlineSpriteResult(PreviewCanvasResult):
    mode: str
    pixels_outlined: int
    color: str | None = None


class OnionViewResult(CanvasResult):
    previous_paths: list[str]
    ghosts: int
    scale: int


class ViewFramesResult(ResultModel):
    frame_paths: list[str]
    frames: int
    scale: int
    columns: int


class FrameDelta(ResultModel):
    from_frame: str
    to_frame: str
    changed_pixels: int
    changed_percent: float
    ground_shift: int | None = None
    seam: bool


class LoopSeam(ResultModel):
    verdict: str
    changed_pixels: int
    median_interior: float
    max_interior: int
    note: str


class LoopMetrics(ResultModel):
    seam: LoopSeam
    transitions: list[FrameDelta]
    duplicate_frames: list[str]
    issues: list[str]


class CheckLoopResult(ResultModel):
    frames: int
    frame_size: str
    loop: LoopMetrics
    preview: str | None = None
