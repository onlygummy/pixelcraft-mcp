"""Schemas for combined canvas inspection."""

from __future__ import annotations

from pydantic import Field

from pixelcraft_mcp.schemas.canvas import CanvasInfoResult, InfoInput, ViewInput
from pixelcraft_mcp.schemas.craft import AsciiRegion


class InspectCanvasInput(ViewInput, InfoInput):
    image: bool = Field(default=True, description="Include a rendered PNG preview")
    ascii_region: AsciiRegion | None = Field(
        default=None,
        description="Include a coordinate-labeled character grid for this region; {} uses the "
        "whole canvas, up to 16384 pixels.",
    )


class InspectCanvasResult(CanvasInfoResult):
    scale: int | None = None
    grid: bool | None = None
    ascii: str | None = None
