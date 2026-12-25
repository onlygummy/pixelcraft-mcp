"""Schemas for pixel drawing and canvas inspection tools."""

from __future__ import annotations

from enum import StrEnum

from PIL import Image as PILImage
from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_BATCH_PIXELS, MAX_DIM, PALETTE_TOP_N
from pixelcraft_mcp.schemas.base import (
    CanvasOp,
    CanvasResult,
    PixelPoint,
    PreviewCanvasResult,
    ResultModel,
    ReviewReport,
)


class CreateCanvasInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str | None = Field(
        default=None,
        description="Exact output path ending in .png (prefer absolute paths). Pass either "
        "path or name; names cannot contain spaces. When the user has not chosen a folder, "
        "put the master in the work folder root.",
    )
    name: str | None = Field(
        default=None,
        description="Friendly base name instead of path: spaces become '_' and the canvas size "
        "is appended, e.g. 'my hero' at 32x32 gives 'my_hero_32x32.png'. May include a folder; "
        "without one it lands in the current directory (the default work folder root).",
    )
    width: int = Field(..., ge=1, le=MAX_DIM, description=f"Canvas width in pixels (1-{MAX_DIM})")
    height: int = Field(..., ge=1, le=MAX_DIM, description=f"Canvas height in pixels (1-{MAX_DIM})")
    background: str = Field(
        default="transparent",
        description="Background color: hex ('#1a1c2c'), CSS name ('white'), or 'transparent'",
    )
    overwrite: bool = Field(default=False, description="Replace the file if it already exists")
    preview: bool = Field(
        default=False, description="If true, also return a rendered image of the new canvas"
    )
    review: bool = Field(
        default=True,
        description="Include a compact quality review in the result (empty canvases omit it)",
    )


class DrawPixelsInput(CanvasOp):
    pixels: list[PixelPoint] = Field(
        ...,
        min_length=1,
        max_length=MAX_BATCH_PIXELS,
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


class TransformOp(StrEnum):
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
    scale: int | None = Field(
        default=None,
        ge=1,
        le=64,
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
        default=8,
        ge=1,
        le=PALETTE_TOP_N,
        description=f"How many of the most-used colors to list (1-{PALETTE_TOP_N})",
    )


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class CreateCanvasResult(CanvasResult):
    width: int
    height: int
    background: str
    review: ReviewReport | None = None


class DrawPixelsResult(PreviewCanvasResult):
    pixels_drawn: int
    skipped_out_of_bounds: int | None = None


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
    top_colors: list[ColorCount]
