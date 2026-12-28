"""Schemas for combined canvas inspection."""

from __future__ import annotations

from typing import Literal

from pydantic import Field

from pixelcraft_mcp.constants import MAX_FRAMES
from pixelcraft_mcp.schemas.analysis import (
    ComponentReport,
    EdgeContrastReport,
    SheetRegionReport,
    SymmetryReport,
    TileSeamReport,
)
from pixelcraft_mcp.schemas.base import ResultModel
from pixelcraft_mcp.schemas.canvas import CanvasInfoResult, InfoInput, ViewInput
from pixelcraft_mcp.schemas.craft import AsciiRegion
from pixelcraft_mcp.schemas.recipes import SpriteRecipe


class InspectCanvasInput(ViewInput, InfoInput):
    frame_index: int | None = Field(
        default=None,
        ge=0,
        lt=MAX_FRAMES,
        description="Inspect this zero-based frame in the project instead of its master",
    )
    image: bool = Field(default=True, description="Include a rendered PNG preview")
    ascii_region: AsciiRegion | None = Field(
        default=None,
        description="Include a coordinate-labeled character grid for this region; {} uses the "
        "whole canvas, up to 16384 pixels.",
    )

    components: bool = Field(
        default=False, description="Measure 4-connected nontransparent islands"
    )
    sheet_regions: bool = Field(
        default=False, description="Find sprite rectangles separated by transparent gutters"
    )
    edge_contrast: bool = Field(
        default=False, description="Find weak luma gaps between touching opaque colors"
    )
    tile_seams: bool = Field(default=False, description="Compare opposite edges of a seamless tile")
    tile_preview: bool = Field(
        default=False, description="Measure seams and show the tile repeated 3x3"
    )
    symmetry_axis: Literal["vertical", "horizontal"] | None = Field(
        default=None, description="Compare both sides of the selected canvas center axis"
    )
    alpha_min: int = Field(
        default=1, ge=1, le=255, description="Minimum alpha for components and sheet regions"
    )
    detail_limit: int = Field(
        default=12, ge=1, le=64, description="Maximum entries per analysis list"
    )


class ProjectSummary(ResultModel):
    version: int
    recipe: SpriteRecipe | None = None
    has_rig: bool
    frames: int


class InspectCanvasResult(CanvasInfoResult):
    frame_index: int | None = None
    duration_ms: int | None = None
    project: ProjectSummary | None = None
    scale: int | None = None
    grid: bool | None = None
    ascii: str | None = None

    components: ComponentReport | None = None
    sheet_regions: SheetRegionReport | None = None
    edge_contrast: EdgeContrastReport | None = None
    tile_seams: TileSeamReport | None = None
    symmetry: SymmetryReport | None = None
    tile_preview: bool | None = None
