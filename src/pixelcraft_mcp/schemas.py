"""Pydantic input and result models for every pixel tool.

Each input model is the single `params` argument of one tool. Result models
are the return annotations of the data-returning tools, so FastMCP publishes
them as output schemas and clients can validate `structured_content`. Field
descriptions are user-facing schema documentation, so wording here matters.
"""

from __future__ import annotations

from enum import Enum
from typing import Any, Dict, List, Optional
from PIL import Image as PILImage
from pydantic import BaseModel, ConfigDict, Field
from pixelcraft_mcp import rig
from pixelcraft_mcp.constants import (MAX_BATCH_OPS, MAX_BATCH_PIXELS, MAX_DIM, MAX_FRAMES, MAX_SCALE, PALETTE_TOP_N)
from pixelcraft_mcp.data.guides import GUIDE_TOPICS


class CanvasOp(BaseModel):
    """Base input for operations that modify an existing canvas."""
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Canvas file path ending in .png. Prefer absolute paths.")
    preview: bool = Field(
        default=False,
        description="If true, also return a rendered image of the canvas after this operation.",
    )
    preview_diff: bool = Field(
        default=False,
        description="With preview=true, show only the region this call changed instead of the "
                    "whole canvas — far cheaper for small edits on a big canvas. Falls back to "
                    "the full canvas when the change is large.",
    )


class CreateCanvasInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Where to save the new canvas; must end in .png. Prefer absolute paths.")
    width: int = Field(..., ge=1, le=MAX_DIM, description=f"Canvas width in pixels (1-{MAX_DIM})")
    height: int = Field(..., ge=1, le=MAX_DIM, description=f"Canvas height in pixels (1-{MAX_DIM})")
    background: str = Field(
        default="transparent",
        description="Background color: hex ('#1a1c2c'), CSS name ('white'), or 'transparent'",
    )
    overwrite: bool = Field(default=False, description="Replace the file if it already exists")
    preview: bool = Field(default=False, description="If true, also return a rendered image of the new canvas")


class PixelPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: int = Field(..., ge=0, description="X coordinate (0 = left edge)")
    y: int = Field(..., ge=0, description="Y coordinate (0 = top edge)")
    color: Optional[str] = Field(
        default=None, description="Color for this point; omit to use the batch default color"
    )


class DrawPixelsInput(CanvasOp):
    pixels: List[PixelPoint] = Field(
        ..., min_length=1, max_length=MAX_BATCH_PIXELS,
        description=f"Points to set (1-{MAX_BATCH_PIXELS} per call)",
    )
    color: str = Field(
        default="#000000",
        description="Default color for points that don't specify their own. 'transparent' erases.",
    )


class DrawLineInput(CanvasOp):
    x0: int = Field(..., description="Start X")
    y0: int = Field(..., description="Start Y")
    x1: int = Field(..., description="End X")
    y1: int = Field(..., description="End Y")
    color: str = Field(default="#000000", description="Line color; 'transparent' erases")
    thickness: int = Field(default=1, ge=1, le=64, description="Line thickness in pixels")


class DrawRectInput(CanvasOp):
    x: int = Field(..., description="Left edge X")
    y: int = Field(..., description="Top edge Y")
    width: int = Field(..., ge=1, description="Rectangle width in pixels")
    height: int = Field(..., ge=1, description="Rectangle height in pixels")
    color: str = Field(default="#000000", description="Color; 'transparent' erases")
    filled: bool = Field(default=True, description="Fill the rectangle; false draws a 1px outline")


class DrawEllipseInput(CanvasOp):
    x: int = Field(..., description="Bounding-box left edge X")
    y: int = Field(..., description="Bounding-box top edge Y")
    width: int = Field(..., ge=1, description="Bounding-box width in pixels")
    height: int = Field(..., ge=1, description="Bounding-box height in pixels")
    color: str = Field(default="#000000", description="Color; 'transparent' erases")
    filled: bool = Field(default=True, description="Fill the ellipse; false draws a 1px outline")


class FloodFillInput(CanvasOp):
    x: int = Field(..., ge=0, description="Seed point X")
    y: int = Field(..., ge=0, description="Seed point Y")
    color: str = Field(..., description="Fill color; 'transparent' erases the region")


class ReplaceColorInput(CanvasOp):
    find: str = Field(..., description="Exact color to replace (hex, CSS name, or 'transparent')")
    replace: str = Field(..., description="New color (hex, CSS name, or 'transparent')")


class TransformOp(str, Enum):
    FLIP_HORIZONTAL = "flip_horizontal"
    FLIP_VERTICAL = "flip_vertical"
    ROTATE_90_CW = "rotate_90_cw"
    ROTATE_90_CCW = "rotate_90_ccw"
    ROTATE_180 = "rotate_180"


_TRANSPOSE = {
    TransformOp.FLIP_HORIZONTAL: PILImage.Transpose.FLIP_LEFT_RIGHT,
    TransformOp.FLIP_VERTICAL: PILImage.Transpose.FLIP_TOP_BOTTOM,
    TransformOp.ROTATE_90_CW: PILImage.Transpose.ROTATE_270,  # PIL rotates counter-clockwise
    TransformOp.ROTATE_90_CCW: PILImage.Transpose.ROTATE_90,
    TransformOp.ROTATE_180: PILImage.Transpose.ROTATE_180,
}


class TransformInput(CanvasOp):
    operation: TransformOp = Field(..., description="Whole-canvas transform to apply")


class ViewInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Canvas file path ending in .png")
    scale: Optional[int] = Field(
        default=None, ge=1, le=64,
        description="Nearest-neighbor display scale; omit to auto-fit to ~512px",
    )
    grid: bool = Field(
        default=False,
        description="Overlay pixel gridlines with coordinate labels every 8px — "
                    "use when planning precise pixel placement",
    )


class InfoInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Canvas file path ending in .png")
    top_n: int = Field(
        default=8, ge=1, le=PALETTE_TOP_N,
        description=f"How many of the most-used colors to list (1-{PALETTE_TOP_N})",
    )


class ExportPngInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Source canvas path ending in .png")
    out_path: str = Field(..., description="Destination path ending in .png")
    scale: int = Field(default=8, ge=1, le=MAX_SCALE, description="Nearest-neighbor upscale factor")


class ExportGifInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    frame_paths: List[str] = Field(
        ..., min_length=2, max_length=MAX_FRAMES,
        description="Canvas PNGs to use as animation frames, in order. All must be the same size.",
    )
    out_path: str = Field(..., description="Destination path ending in .gif")
    duration_ms: int = Field(default=100, ge=20, le=5000, description="Time per frame in milliseconds")
    durations_ms: Optional[List[int]] = Field(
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

    frame_paths: List[str] = Field(
        ..., min_length=1, max_length=MAX_FRAMES,
        description="Canvas PNGs to pack, in order. All must be the same size.",
    )
    out_path: str = Field(..., description="Destination path ending in .png")
    columns: Optional[int] = Field(
        default=None, ge=1,
        description="Frames per row; omit to lay out all frames in a single row",
    )


class DuplicateCanvasInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Source canvas path ending in .png")
    dest_path: str = Field(..., description="Destination path ending in .png")
    overwrite: bool = Field(default=False, description="Replace the destination if it already exists")


class PasteMode(str, Enum):
    REPLACE = "replace"
    OVER = "over"


class CopyRegionInput(CanvasOp):
    x: int = Field(..., ge=0, description="Source region left edge X")
    y: int = Field(..., ge=0, description="Source region top edge Y")
    width: int = Field(..., ge=1, description="Region width in pixels")
    height: int = Field(..., ge=1, description="Region height in pixels")
    dest_path: Optional[str] = Field(
        default=None, description="Destination canvas; omit to copy within the source canvas"
    )
    dest_x: int = Field(..., description="Destination X for the region's top-left (may be negative; clips)")
    dest_y: int = Field(..., description="Destination Y for the region's top-left (may be negative; clips)")
    mode: PasteMode = Field(
        default=PasteMode.OVER,
        description="'over' composites respecting transparency; 'replace' overwrites the rect including alpha",
    )


class ShiftCanvasInput(CanvasOp):
    dx: int = Field(..., ge=-MAX_DIM, le=MAX_DIM, description="Horizontal shift in pixels (positive = right)")
    dy: int = Field(..., ge=-MAX_DIM, le=MAX_DIM, description="Vertical shift in pixels (positive = down)")
    wrap: bool = Field(default=False, description="Wrap pixels around edges instead of shifting them off-canvas")


class Anchor(str, Enum):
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
    Anchor.TOP_LEFT: (0.0, 0.0), Anchor.TOP: (0.5, 0.0), Anchor.TOP_RIGHT: (1.0, 0.0),
    Anchor.LEFT: (0.0, 0.5), Anchor.CENTER: (0.5, 0.5), Anchor.RIGHT: (1.0, 0.5),
    Anchor.BOTTOM_LEFT: (0.0, 1.0), Anchor.BOTTOM: (0.5, 1.0), Anchor.BOTTOM_RIGHT: (1.0, 1.0),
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
    palette: List[str] = Field(
        ..., min_length=1, max_length=64,
        description="Allowed colors (hex or CSS names); every opaque pixel snaps to the nearest one",
    )


class OutlineMode(str, Enum):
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
    previous_paths: List[str] = Field(
        ..., min_length=1, max_length=3,
        description="Earlier frames, most recent first; drawn as fading ghosts under the current frame",
    )
    tint: Optional[str] = Field(
        default=None,
        description="Optional color for ghost silhouettes (e.g. '#ff00ff'); omit to show dimmed originals",
    )
    scale: Optional[int] = Field(
        default=None, ge=1, le=64,
        description="Display scale; omit to auto-fit to ~512px",
    )


class ViewFramesInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    frame_paths: List[str] = Field(
        ..., min_length=1, max_length=64,
        description="Same-size canvas PNGs to lay out as a filmstrip, in order",
    )
    columns: Optional[int] = Field(default=None, ge=1, description="Frames per row; omit for a single row")
    scale: Optional[int] = Field(
        default=None, ge=1, le=MAX_SCALE,
        description="Display scale; omit to auto-fit the strip to ~1024px wide",
    )


class SliceSpritesheetInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Spritesheet PNG to slice")
    frame_width: int = Field(..., ge=1, le=MAX_DIM, description="Width of each frame in pixels")
    frame_height: int = Field(..., ge=1, le=MAX_DIM, description="Height of each frame in pixels")
    out_dir: str = Field(..., description="Directory to write frame PNGs into (created if missing)")
    prefix: str = Field(
        default="frame", pattern=r"^[A-Za-z0-9_-]+$",
        description="Output filename prefix; frames are written as '<prefix>_f00.png', '<prefix>_f01.png', ...",
    )
    skip_empty: bool = Field(default=True, description="Skip fully transparent tiles")
    overwrite: bool = Field(default=False, description="Replace existing frame files")


class BuildRampInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    color: str = Field(..., description="Base (midtone) color of the material, hex or CSS name")
    steps: int = Field(default=5, ge=3, le=9, description="Ramp length; 5 typical, 7 for hero materials")
    hue_shift_deg: float = Field(
        default=18.0, ge=0.0, le=45.0,
        description="Hue rotation per step: shadows toward blue, highlights toward warm. "
                    "18 = natural, 25-30 = dramatic/sunny, 0 = flat tints",
    )


class GradientKind(str, Enum):
    LINEAR = "linear"
    RADIAL = "radial"


class DitherPattern(str, Enum):
    NONE = "none"
    CHECKER = "checker"
    BAYER2 = "bayer2"
    BAYER4 = "bayer4"


class PaintOver(str, Enum):
    ALL = "all"
    OPAQUE = "opaque"
    TRANSPARENT = "transparent"


class DrawGradientInput(CanvasOp):
    x: int = Field(..., description="Region left edge X")
    y: int = Field(..., description="Region top edge Y")
    width: int = Field(..., ge=1, description="Region width in pixels")
    height: int = Field(..., ge=1, description="Region height in pixels")
    colors: List[str] = Field(
        ..., min_length=2, max_length=16,
        description="Gradient colors in order (start -> end); use a ramp from build_ramp",
    )
    kind: GradientKind = Field(default=GradientKind.LINEAR, description="'linear' or 'radial'")
    angle_deg: float = Field(
        default=90.0, ge=-360.0, le=360.0,
        description="Linear only: gradient direction; 0 = left-to-right, 90 = top-to-bottom",
    )
    center_x: Optional[int] = Field(default=None, description="Radial only: center X (default region center)")
    center_y: Optional[int] = Field(default=None, description="Radial only: center Y (default region center)")
    radius: Optional[float] = Field(
        default=None, gt=0,
        description="Radial only: distance at which the last color is reached (default: to region corner)",
    )
    dither: DitherPattern = Field(
        default=DitherPattern.NONE,
        description="Blend bands with ordered dithering: 'bayer4' smoothest (skies), "
                    "'checker' coarse retro, 'none' for hard bands",
    )
    paint_over: PaintOver = Field(
        default=PaintOver.ALL,
        description="'all' paints everything; 'opaque' only over existing art (shade a sprite); "
                    "'transparent' only empty pixels (fill a background behind art)",
    )
    target: Optional[str] = Field(
        default=None,
        description="Only paint pixels currently of this exact color — gradient-shade one "
                    "flat region (e.g. the water inside a bottle) without touching neighbors",
    )


class ShadeMode(str, Enum):
    FORM = "form"
    BEVEL = "bevel"
    SPHERE = "sphere"
    CYLINDER_UPRIGHT = "cylinder_upright"
    CYLINDER_SIDE = "cylinder_side"


class LightDirection(str, Enum):
    TOP_LEFT = "top_left"
    TOP = "top"
    TOP_RIGHT = "top_right"
    LEFT = "left"
    RIGHT = "right"
    BOTTOM_LEFT = "bottom_left"
    BOTTOM = "bottom"
    BOTTOM_RIGHT = "bottom_right"


class ShadeRegionInput(CanvasOp):
    mode: ShadeMode = Field(
        ...,
        description="'form' any organic silhouette (bodies, foliage clumps, clouds, cloth) — "
                    "rounds every lobe on its own; 'sphere' round things (fruit, heads, orbs); "
                    "'cylinder_upright' bottles/trunks/limbs; 'cylinder_side' barrels/logs lying "
                    "down; 'bevel' flat-faced things (armor plates, crates, UI, stone blocks)",
    )
    light: LightDirection = Field(
        default=LightDirection.TOP_LEFT,
        description="Where the light comes FROM. Use the same value for every region of one artwork!",
    )
    target: Optional[str] = Field(
        default=None,
        description="Only shade pixels of this exact color; omit to shade every flat color "
                    "region on the canvas independently",
    )
    ramp: Optional[List[str]] = Field(
        default=None, min_length=3, max_length=9,
        description="Explicit dark->light ramp to shade with; omit to auto-build one from "
                    "each region's color (recommended)",
    )
    levels: int = Field(
        default=2, ge=1, le=3,
        description="Bevel only: shadow/highlight bands per side (2 = base±2 -> 5-color ramp)",
    )
    band_px: int = Field(default=1, ge=1, le=8, description="Bevel only: thickness of each band in pixels")


class PaintGridInput(CanvasOp):
    x: int = Field(default=0, description="Canvas X where the grid's left column lands")
    y: int = Field(default=0, description="Canvas Y where the grid's top row lands")
    rows: List[str] = Field(
        ..., min_length=1, max_length=MAX_DIM,
        description="The art as text, one string per pixel row; row length = width in pixels",
    )
    legend: dict[str, str] = Field(
        ...,
        description="Map from single characters used in rows to colors (hex/CSS/'transparent'). "
                    "'.' and ' ' skip (leave the canvas untouched) unless remapped here.",
    )


class Point2D(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: int = Field(..., description="X coordinate")
    y: int = Field(..., description="Y coordinate")


class DrawPolygonInput(CanvasOp):
    points: List[Point2D] = Field(
        ..., min_length=3, max_length=256,
        description="Vertices in order; the shape is closed automatically. May sit partly "
                    "off-canvas (clips).",
    )
    color: str = Field(default="#000000", description="Color; 'transparent' erases")
    filled: bool = Field(default=True, description="Fill the polygon; false draws a 1px outline")


class DrawCurveInput(CanvasOp):
    x0: int = Field(..., description="Start point X")
    y0: int = Field(..., description="Start point Y")
    x1: int = Field(..., description="End point X")
    y1: int = Field(..., description="End point Y")
    cx: int = Field(..., description="First control point X — the curve bends toward it")
    cy: int = Field(..., description="First control point Y")
    cx2: Optional[int] = Field(
        default=None, description="Second control point X; give both cx2/cy2 for an S-curve (cubic)"
    )
    cy2: Optional[int] = Field(default=None, description="Second control point Y")
    color: str = Field(default="#000000", description="Color; 'transparent' erases")
    thickness: int = Field(default=1, ge=1, le=32, description="Stroke thickness in pixels")


class SpaaInput(CanvasOp):
    strength: float = Field(
        default=0.5, ge=0.05, le=1.0,
        description="How strongly the intermediate pixel reads: 0.5 is the classic half-tone",
    )
    background: Optional[str] = Field(
        default=None,
        description="Treat this color as the background to blend against. Omit for sprites on "
                    "transparency — edge pixels then use partial ALPHA, which composites "
                    "correctly over any backdrop instead of baking one in.",
    )
    edges: bool = Field(
        default=True, description="Soften the outer staircase corners of the silhouette"
    )
    interior: bool = Field(
        default=False,
        description="Also smooth staircase boundaries between two flat color regions inside "
                    "the art. Skip on sprites under ~32px — it muddies small details.",
    )


class AsciiViewInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Canvas file path ending in .png")
    x: int = Field(default=0, ge=0, description="Region left edge X")
    y: int = Field(default=0, ge=0, description="Region top edge Y")
    width: Optional[int] = Field(default=None, ge=1, description="Region width; omit for full canvas")
    height: Optional[int] = Field(default=None, ge=1, description="Region height; omit for full canvas")


class MirrorDirection(str, Enum):
    LEFT_TO_RIGHT = "left_to_right"
    RIGHT_TO_LEFT = "right_to_left"
    TOP_TO_BOTTOM = "top_to_bottom"
    BOTTOM_TO_TOP = "bottom_to_top"


class MirrorInput(CanvasOp):
    direction: MirrorDirection = Field(
        ...,
        description="Which half is the source: 'left_to_right' copies the left half, "
                    "mirrored, onto the right half",
    )
    axis: Optional[int] = Field(
        default=None, ge=0,
        description="Column (or row) the mirror reflects across; that line stays fixed. "
                    "Omit for the canvas center.",
    )


class BatchOperation(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    op: str = Field(
        ...,
        description="Operation name, e.g. 'draw_rect', "
                    "'paint_grid', 'shade_region'. See batch's docstring for the list.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="That operation's arguments, minus 'path' (the batch supplies it) and "
                    "minus preview flags (ignored per-op).",
    )


class BatchInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Canvas every operation applies to; must end in .png")
    operations: List[BatchOperation] = Field(
        ..., min_length=1, max_length=MAX_BATCH_OPS,
        description=f"Operations to run in order (1-{MAX_BATCH_OPS})",
    )
    stop_on_error: bool = Field(
        default=True,
        description="Stop at the first failing operation. False runs the rest and reports "
                    "every failure — useful when operations are independent.",
    )
    preview: bool = Field(
        default=False, description="Return a rendered image of the canvas after the whole batch"
    )
    preview_diff: bool = Field(
        default=False,
        description="With preview=true, show only the region the whole batch changed",
    )


class PalettesInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Optional[str] = Field(
        default=None,
        description="Palette to fetch in full; omit to list all palettes with notes",
    )


class GuideInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    topic: Optional[str] = Field(
        default=None,
        description=f"One of: {', '.join(GUIDE_TOPICS)}. Omit for the core workflow "
                    "plus the topic list.",
    )


class PartAnchor(str, Enum):
    BOTTOM = "bottom"
    CENTER = "center"
    TOP = "top"


class RigPart(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str = Field(
        ..., min_length=1,
        description="Part name. Use head/torso/arm_back/arm_front/leg_back/leg_front "
                    "to make the built-in motions work with no extra wiring.",
    )
    x: int = Field(..., ge=0, description="Box left edge in the source canvas")
    y: int = Field(..., ge=0, description="Box top edge in the source canvas")
    width: int = Field(..., ge=1, le=MAX_DIM, description="Box width in pixels")
    height: int = Field(..., ge=1, le=MAX_DIM, description="Box height in pixels")
    at_x: Optional[int] = Field(
        default=None,
        description="Where this part lands in the frame; defaults to x. Set at_x/at_y when "
                    "the sprite is drawn as a parts sheet with limbs laid out separately — "
                    "that is the only way two parts can overlap in the frame, which a true "
                    "side view needs. May be negative.",
    )
    at_y: Optional[int] = Field(default=None, description="Frame Y for this part; defaults to y")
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
    pivot_x: Optional[int] = Field(
        default=None, ge=0,
        description="Joint X the part swings about, box-local (0 = box's left pixel). "
                    "Defaults to the box's center column.",
    )
    pivot_y: Optional[int] = Field(
        default=None, ge=0,
        description="Joint Y, box-local. Defaults to 0 (top row) — where a limb hangs "
                    "from: hip, shoulder, knee, elbow. Set it to the bottom row for a "
                    "head that should nod about the neck.",
    )
    parent: Optional[str] = Field(
        default=None,
        description="Part this one hangs from. A child's joint follows its parent's "
                    "swing: give shin_front parent='leg_front' and the shin rides the "
                    "thigh while bending at the knee. Leave the child's at_x/at_y unset "
                    "and its pivot snaps onto the parent's bottom row, under the parent's "
                    "pivot — the usual knee/elbow placement, no coordinates needed.",
    )


class DefineRigInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    rig_path: str = Field(..., description="Where to save the rig; must end in .json")
    source: str = Field(..., description="The drawn sprite this rig describes; a .png canvas path")
    parts: List[RigPart] = Field(
        ..., min_length=1, max_length=rig.MAX_PARTS,
        description=f"Boxes naming each movable piece of the sprite (1-{rig.MAX_PARTS}). "
                    "Together they should cover every drawn pixel — anything outside "
                    "every box is dropped from every rendered frame.",
    )
    frame_width: Optional[int] = Field(
        default=None, ge=1, le=MAX_DIM,
        description="Rendered frame width; defaults to the source canvas width. Set it when "
                    "the source is a parts sheet whose empty space should not end up in frames.",
    )
    frame_height: Optional[int] = Field(
        default=None, ge=1, le=MAX_DIM, description="Rendered frame height; defaults to the source height"
    )
    notes: Optional[str] = Field(default=None, description="Free-text note stored with the rig")
    overwrite: bool = Field(default=False, description="Replace the rig file if it already exists")
    preview: bool = Field(
        default=True,
        description="Return the sprite with labelled part boxes drawn over it, and any "
                    "uncovered art flagged in magenta. Keep this on — a wrong box is "
                    "invisible in JSON and obvious in the picture.",
    )
    scale: Optional[int] = Field(
        default=None, ge=1, le=64, description="Preview scale; omit to auto-fit to ~512px"
    )


class RenderMotionInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    rig_path: str = Field(..., description="Rig JSON describing the sprite's parts")
    out_dir: str = Field(..., description="Directory to write frame PNGs into (created if missing)")
    motion: Optional[str] = Field(
        default=None,
        description=f"Built-in motion to play: {', '.join(rig.MOTION_NAMES)}. "
                    "See motions for what each one does.",
    )
    custom: Optional[dict] = Field(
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
    ground_lock: Optional[bool] = Field(
        default=None,
        description="Keep the lowest pixel of every frame on the rest pose's floor line, "
                    "so planted feet never sink or float and the body bob falls out of "
                    "the leg angles. Omit to use the motion's default (on for walk/run). "
                    "Turn off for scenes and flying things.",
    )
    frames: Optional[int] = Field(
        default=None, ge=2, le=MAX_FRAMES,
        description="Frames in the loop; omit to use the preset's natural count "
                    "(8 for walk/run, 4 for idle/bob). More frames means smoother, not better — "
                    "8-12 is the pixel-art norm.",
    )
    source: Optional[str] = Field(
        default=None, description="Override the source canvas recorded in the rig"
    )
    prefix: str = Field(
        default="frame", pattern=r"^[A-Za-z0-9_-]+$",
        description="Frames are written as '<prefix>_f00.png', '<prefix>_f01.png', ...",
    )
    overwrite: bool = Field(default=False, description="Replace existing frame files")
    preview: bool = Field(
        default=True, description="Return the rendered frames as one filmstrip image"
    )
    columns: Optional[int] = Field(default=None, ge=1, description="Filmstrip frames per row")


class MotionsInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: Optional[str] = Field(
        default=None,
        description="Motion to inspect in full; omit to list them all with notes",
    )


class LintInput(CanvasOp):
    max_colors: int = Field(
        default=16, ge=2, le=256,
        description="Color budget: 16 for sprites, 32 for full scenes",
    )
    fix: bool = Field(
        default=False,
        description="Merge near-duplicate colors and clean stray pixels in place. Safe: "
                    "high-contrast single pixels (eyes, glints) and dither patterns are "
                    "never touched.",
    )


# ---------------------------------------------------------------------------
# Tool result payloads (MCP output schemas)
# ---------------------------------------------------------------------------


class ResultModel(BaseModel):
    """Base for every tool result payload published as an output schema."""

    model_config = ConfigDict(extra="forbid")


class CanvasResult(ResultModel):
    canvas: str


class PreviewCanvasResult(CanvasResult):
    preview: Optional[str] = Field(
        default=None,
        description="Label of the changed region when preview_diff cropped the image.",
    )


class CreateCanvasResult(CanvasResult):
    width: int
    height: int
    background: str


class DrawPixelsResult(PreviewCanvasResult):
    pixels_drawn: int
    skipped_out_of_bounds: Optional[int] = None


class DrawLineResult(PreviewCanvasResult):
    line: str
    color: str


class DrawRectResult(PreviewCanvasResult):
    rect: str
    color: str
    filled: bool


class DrawEllipseResult(PreviewCanvasResult):
    ellipse: str
    color: str
    filled: bool


class FloodFillResult(PreviewCanvasResult):
    seed: str
    color: str


class ReplaceColorResult(PreviewCanvasResult):
    find: str
    replace: str
    pixels_changed: int


class TransformCanvasResult(PreviewCanvasResult):
    operation: str
    width: int
    height: int


class ViewCanvasResult(CanvasResult):
    width: int
    height: int
    scale: int
    grid: bool


class ColorCount(ResultModel):
    color: str
    count: int


class CanvasInfoResult(CanvasResult):
    width: int
    height: int
    unique_colors: int
    has_transparency: bool
    top_colors: List[ColorCount]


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
    frame_paths: List[str]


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
    color: Optional[str] = None


class OnionViewResult(CanvasResult):
    previous_paths: List[str]
    ghosts: int
    scale: int


class ViewFramesResult(ResultModel):
    frame_paths: List[str]
    frames: int
    scale: int
    columns: int


class BuildRampResult(ResultModel):
    ramp: List[str]
    base_index: int
    base: str


class DrawGradientResult(PreviewCanvasResult):
    region: str
    kind: str
    dither: str
    pixels_painted: int


class ShadeRegionResult(PreviewCanvasResult):
    mode: str
    light: str
    regions_shaded: int
    pixels_shaded: int


class DrawPolygonResult(PreviewCanvasResult):
    vertices: int
    color: str
    filled: bool


class DrawCurveResult(PreviewCanvasResult):
    # The payload key is the JSON word "from"; expose it as-is in the output
    # schema (FastMCP requests the schema with by_alias=False) and the alias
    # keeps validation working too.
    from_: str = Field(alias="from")
    to: str
    kind: str
    pixels_drawn: int

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema, handler):
        schema = handler(core_schema)
        props = schema.get("properties", {})
        if "from_" in props:
            props["from"] = props.pop("from_")
        schema["required"] = [
            "from" if name == "from_" else name
            for name in schema.get("required", [])
        ]
        return schema


class SpaaResult(PreviewCanvasResult):
    edge_pixels: int
    interior_pixels: int
    strength: float


class PaintGridResult(PreviewCanvasResult):
    at: str
    pixels_drawn: int
    skipped_out_of_bounds: Optional[int] = None


class MirrorCanvasResult(PreviewCanvasResult):
    direction: str
    axis: float


class LintResult(PreviewCanvasResult):
    score: int
    colors: int
    near_duplicates: int
    strays: int
    outline_coverage: Optional[float] = None
    issues: List[str]
    fixed: Optional[Dict[str, int]] = None
    score_after: Optional[int] = None


class DefineRigResult(ResultModel):
    rig: str
    source: str
    frame_size: str
    parts: List[str]
    uncovered_pixels: Optional[int] = None
    warning: Optional[str] = None


class RenderMotionResult(ResultModel):
    rig: str
    source: str
    motion: str
    frames: int
    frame_size: str
    ground_lock: bool
    out_dir: str
    frame_paths: List[str]
    next: str
    unused_motion_parts: Optional[str] = None
    preview: Optional[str] = None


class MotionSummary(ResultModel):
    name: str
    frames: int
    notes: str
    drives: List[str]


class MotionsResult(ResultModel):
    motions: Optional[List[MotionSummary]] = None
    part_names: Optional[List[str]] = None
    tip: Optional[str] = None
    name: Optional[str] = None
    frames: Optional[int] = None
    ground: Optional[bool] = None
    lift: Optional[Any] = None
    notes: Optional[str] = None
    parts: Optional[Dict[str, Dict[str, Any]]] = None


class BatchResult(PreviewCanvasResult):
    ok: int
    pixels_changed: Optional[int] = None
    failed: Optional[List[str]] = None


class PaletteSummary(ResultModel):
    name: str
    size: int
    notes: str


class PalettesResult(ResultModel):
    palettes: Optional[List[PaletteSummary]] = None
    tip: Optional[str] = None
    name: Optional[str] = None
    colors: Optional[List[str]] = None
    notes: Optional[str] = None
