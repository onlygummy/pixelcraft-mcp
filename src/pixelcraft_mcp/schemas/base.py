"""Shared bases for input and result models.

Every input model either subclasses `CanvasOp` or declares its own
`model_config`; every result model subclasses `ResultModel`, `CanvasResult`,
or `PreviewCanvasResult` so FastMCP publishes them as output schemas.
"""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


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


class PixelPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: int = Field(..., ge=0, description="X coordinate (0 = left edge)")
    y: int = Field(..., ge=0, description="Y coordinate (0 = top edge)")
    color: Optional[str] = Field(
        default=None, description="Color for this point; omit to use the batch default color"
    )


class Point2D(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: int = Field(..., description="X coordinate")
    y: int = Field(..., description="Y coordinate")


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
