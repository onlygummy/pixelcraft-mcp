"""Input and output contracts for read-only pixel measurements."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_DIM
from pixelcraft_mcp.schemas.base import ResultModel
from pixelcraft_mcp.schemas.projects import AnimationSource


class PixelBounds(ResultModel):
    x: int = Field(ge=0)
    y: int = Field(ge=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)


class ComponentBounds(PixelBounds):
    pixels: int


class ComponentReport(ResultModel):
    bounds: PixelBounds | None
    pixels: int
    count: int
    single_pixels: int
    largest: list[ComponentBounds]


class SheetRegionReport(ResultModel):
    count: int
    regions: list[PixelBounds]


class EdgeContact(ResultModel):
    colors: tuple[str, str]
    luma_gap: float
    contacts: int
    example: tuple[int, int, int, int]


class EdgeContrastReport(ResultModel):
    contacts: int
    pair_count: int
    weakest: list[EdgeContact]


class SeamOffsets(ResultModel):
    count: int
    offsets: list[int]


class TileSeamReport(ResultModel):
    left_right: SeamOffsets
    top_bottom: SeamOffsets


class SymmetryReport(ResultModel):
    axis: Literal["vertical", "horizontal"]
    checked: int
    different: int
    samples: list[tuple[int, int, int, int]]


class CompareCanvasInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    before: str = Field(description="Original PNG path")
    after: str = Field(description="Edited PNG path with matching dimensions")
    expected_region: PixelBounds | None = Field(
        default=None, description="Count changes outside this rectangle; omit for the entire canvas"
    )
    sample_limit: int = Field(default=12, ge=0, le=64, description="Maximum changed pixel samples")


class PixelChange(ResultModel):
    x: int
    y: int
    kind: Literal["added", "removed", "modified"]


class CompareCanvasResult(ResultModel):
    before: str
    after: str
    bounds: PixelBounds | None
    changed: int
    added: int
    removed: int
    modified: int
    outside_region: int
    samples: list[PixelChange]


class PlanFrameAlignmentInput(AnimationSource):
    anchor: Literal["ground", "center"] = Field(
        default="ground",
        description="Ground aligns only Y by default; center aligns X and Y. Both use the alpha bounds.",
    )
    target_x: int | None = Field(
        default=None,
        ge=0,
        lt=MAX_DIM,
        description="Optional explicit X target for the center column",
    )
    target_y: int | None = Field(
        default=None,
        ge=0,
        lt=MAX_DIM,
        description="Optional explicit Y target for ground or center",
    )
    alpha_min: int = Field(default=1, ge=1, le=255, description="Minimum included alpha, e.g. 128")


class AlignmentFrame(ResultModel):
    canvas: str
    frame_index: int | None = None
    bounds: PixelBounds | None
    dx: int | None
    dy: int | None
    clipped_pixels: int | None


class PlanFrameAlignmentResult(ResultModel):
    project: str | None = None
    project_revision: str | None = None
    anchor: Literal["ground", "center"]
    target_x: int | None
    target_y: int | None
    frames: list[AlignmentFrame]
