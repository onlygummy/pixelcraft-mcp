"""Schemas for pixel-art craft tools: ramps, gradients, shading, grids, lint."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_DIM, MAX_SCALE
from pixelcraft_mcp.schemas.base import (
    CanvasOp,
    CanvasResult,
    Point2D,
    PreviewCanvasResult,
    ResultModel,
)
from pixelcraft_mcp.schemas.frames import OutlineMode


class BuildRampInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    color: str = Field(..., description="Base (midtone) color of the material, hex or CSS name")
    steps: int = Field(
        default=5, ge=3, le=9, description="Ramp length; 5 typical, 7 for hero materials"
    )
    hue_shift_deg: float = Field(
        default=18.0,
        ge=0.0,
        le=45.0,
        description="Hue rotation per step: shadows toward blue, highlights toward warm. "
        "18 = natural, 25-30 = dramatic/sunny, 0 = flat tints",
    )


class GradientKind(StrEnum):
    LINEAR = "linear"
    RADIAL = "radial"


class DitherPattern(StrEnum):
    NONE = "none"
    CHECKER = "checker"
    BAYER2 = "bayer2"
    BAYER4 = "bayer4"


class PaintOver(StrEnum):
    ALL = "all"
    OPAQUE = "opaque"
    TRANSPARENT = "transparent"


class DrawGradientInput(CanvasOp):
    x: int = Field(..., description="Region left edge X")
    y: int = Field(..., description="Region top edge Y")
    width: int = Field(..., ge=1, description="Region width in pixels")
    height: int = Field(..., ge=1, description="Region height in pixels")
    colors: list[str] = Field(
        ...,
        min_length=2,
        max_length=16,
        description="Gradient colors in order (start -> end); use a ramp from build_ramp",
    )
    kind: GradientKind = Field(default=GradientKind.LINEAR, description="'linear' or 'radial'")
    angle_deg: float = Field(
        default=90.0,
        ge=-360.0,
        le=360.0,
        description="Linear only: gradient direction; 0 = left-to-right, 90 = top-to-bottom",
    )
    center_x: int | None = Field(
        default=None, description="Radial only: center X (default region center)"
    )
    center_y: int | None = Field(
        default=None, description="Radial only: center Y (default region center)"
    )
    radius: float | None = Field(
        default=None,
        gt=0,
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
    target: str | None = Field(
        default=None,
        description="Only paint pixels currently of this exact color — gradient-shade one "
        "flat region (e.g. the water inside a bottle) without touching neighbors",
    )


class ShadeMode(StrEnum):
    FORM = "form"
    BEVEL = "bevel"
    SPHERE = "sphere"
    CYLINDER_UPRIGHT = "cylinder_upright"
    CYLINDER_SIDE = "cylinder_side"


class LightDirection(StrEnum):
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
    target: str | None = Field(
        default=None,
        description="Only shade pixels of this exact color; omit to shade every flat color "
        "region on the canvas independently",
    )
    ramp: list[str] | None = Field(
        default=None,
        min_length=3,
        max_length=9,
        description="Explicit dark->light ramp to shade with; omit to auto-build one from "
        "each region's color (recommended)",
    )
    levels: int = Field(
        default=2,
        ge=1,
        le=3,
        description="Bevel only: shadow/highlight bands per side (2 = base±2 -> 5-color ramp)",
    )
    band_px: int = Field(
        default=1, ge=1, le=8, description="Bevel only: thickness of each band in pixels"
    )


class PaintGridInput(CanvasOp):
    x: int = Field(default=0, description="Canvas X where the grid's left column lands")
    y: int = Field(default=0, description="Canvas Y where the grid's top row lands")
    rows: list[str] = Field(
        ...,
        min_length=1,
        max_length=MAX_DIM,
        description="The art as text, one string per pixel row; row length = width in pixels",
    )
    legend: dict[str, str] = Field(
        ...,
        description="Map from single characters used in rows to colors (hex/CSS/'transparent'). "
        "'.' and ' ' skip (leave the canvas untouched) unless remapped here.",
    )


class DrawPolygonInput(CanvasOp):
    points: list[Point2D] = Field(
        ...,
        min_length=3,
        max_length=256,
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
    cx2: int | None = Field(
        default=None, description="Second control point X; give both cx2/cy2 for an S-curve (cubic)"
    )
    cy2: int | None = Field(default=None, description="Second control point Y")
    color: str = Field(default="#000000", description="Color; 'transparent' erases")
    thickness: int = Field(default=1, ge=1, le=32, description="Stroke thickness in pixels")


class SpaaInput(CanvasOp):
    strength: float = Field(
        default=0.5,
        ge=0.05,
        le=1.0,
        description="How strongly the intermediate pixel reads: 0.5 is the classic half-tone",
    )
    background: str | None = Field(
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


class AsciiRegion(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    x: int = Field(default=0, ge=0, description="Region left edge X")
    y: int = Field(default=0, ge=0, description="Region top edge Y")
    width: int | None = Field(default=None, ge=1, description="Region width; omit for full canvas")
    height: int | None = Field(
        default=None, ge=1, description="Region height; omit for full canvas"
    )


class AsciiViewInput(AsciiRegion):
    path: str = Field(..., description="Canvas file path ending in .png")


class MirrorDirection(StrEnum):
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
    axis: int | None = Field(
        default=None,
        ge=0,
        description="Column (or row) the mirror reflects across; that line stays fixed. "
        "Omit for the canvas center.",
    )


class LintInput(CanvasOp):
    max_colors: int = Field(
        default=16,
        ge=2,
        le=256,
        description="Color budget: 16 for sprites, 32 for full scenes",
    )
    fix: bool = Field(
        default=False,
        description="Merge near-duplicate colors and clean stray pixels in place. Safe: "
        "high-contrast single pixels (eyes, glints) and dither patterns are "
        "never touched.",
    )


class StyleReportInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(..., description="Canvas file path ending in .png")
    max_colors: int = Field(
        default=16,
        ge=2,
        le=256,
        description="Color budget to compare against: 16 for sprites, 32 for full scenes",
    )


class FinishPieceInput(CanvasOp):
    palette: list[str] | None = Field(
        default=None,
        min_length=1,
        max_length=64,
        description="Optional allowed colors (hex or CSS names); opaque pixels snap to the "
        "nearest entry before the outline is drawn",
    )
    outline: OutlineMode | None = Field(
        default=None,
        description="Draw a 1px outline when set: 'solid' uses outline_color, 'selective' "
        "derives a darker, cooler outline from the art it touches. Omit to keep the "
        "current edge.",
    )
    outline_color: str = Field(default="#000000", description="Outline color for outline='solid'")
    lint_fix: bool = Field(
        default=True,
        description="Merge near-duplicate colors and clean stray pixels before the AA pass",
    )
    spaa: bool = Field(
        default=False,
        description="Finish with sub-pixel anti-aliasing: soften silhouette staircase corners",
    )
    spaa_strength: float = Field(
        default=0.5, ge=0.05, le=1.0, description="How strongly SPAA intermediate pixels read"
    )
    max_colors: int = Field(default=16, ge=2, le=256, description="Color budget for the lint pass")
    export_path: str | None = Field(
        default=None,
        description="Optional exact destination .png for a crisp nearest-neighbor export. "
        "Pass either export_path or export_name. In the default work folder the export sits "
        "in the folder root beside the master canvas.",
    )
    export_name: str | None = Field(
        default=None,
        description="Friendly base name for the export instead of export_path: spaces become '_' "
        "and '@<export_scale>x.png' is appended, e.g. 'my gem' gives 'my_gem@8x.png'. Saved "
        "next to the canvas (the work folder root) unless the name includes a folder.",
    )
    export_scale: int = Field(
        default=8, ge=1, le=MAX_SCALE, description="Upscale factor for the export"
    )


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class BuildRampResult(ResultModel):
    ramp: list[str]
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
            "from" if name == "from_" else name for name in schema.get("required", [])
        ]
        return schema


class SpaaResult(PreviewCanvasResult):
    edge_pixels: int
    interior_pixels: int
    strength: float


class PaintGridResult(PreviewCanvasResult):
    at: str
    pixels_drawn: int
    skipped_out_of_bounds: int | None = None


class MirrorCanvasResult(PreviewCanvasResult):
    direction: str
    axis: float


class LintResult(PreviewCanvasResult):
    score: int
    colors: int
    near_duplicates: int
    strays: int
    outline_coverage: float | None = None
    issues: list[str]
    fixed: dict[str, int] | None = None
    score_after: int | None = None


class FinishPieceResult(PreviewCanvasResult):
    applied: list[str]
    exported: str | None = None


class RampMetrics(ResultModel):
    luma_min: float
    luma_max: float
    luma_range: float
    largest_gap: float


class ValueMetrics(ResultModel):
    shadow_percent: float
    mid_percent: float
    highlight_percent: float


class HueMetrics(ResultModel):
    chromatic_colors: int
    hue_shift_pairs: int
    warm_shift_percent: float | None = None


class SilhouetteMetrics(ResultModel):
    opaque_percent: float
    bbox: str | None = None
    symmetry_percent: float


class OutlineMetrics(ResultModel):
    coverage: float | None = None
    edge_pixels: int


class StyleReportResult(CanvasResult):
    colors: int
    budget: int
    over_budget: bool
    near_duplicate_pairs: int
    pure_colors: int
    ramp: RampMetrics
    value: ValueMetrics
    hue: HueMetrics
    silhouette: SilhouetteMetrics
    outline: OutlineMetrics
    dither_percent: float
    tips: list[str]
