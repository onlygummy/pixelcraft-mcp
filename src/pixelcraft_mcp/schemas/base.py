"""Shared bases for input and result models.

Every input model either subclasses `CanvasOp` or declares its own
`model_config`; every result model subclasses `ResultModel`, `CanvasResult`,
or `PreviewCanvasResult` so FastMCP publishes them as output schemas.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class CanvasOp(BaseModel):
    """Base input for operations that modify an existing canvas."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(
        ..., description="Master .pixelcraft project or legacy .png path. Prefer absolute paths."
    )
    preview: bool = Field(
        default=False,
        description="If true, also return a rendered image of the canvas after this operation.",
    )
    preview_diff: bool = Field(
        default=False,
        description="Implies preview=true and shows only the region this call changed "
        "instead of the whole canvas — far cheaper for small edits on a big canvas. "
        "Falls back to the full canvas when the change is large.",
    )
    review: bool = Field(
        default=True,
        description="Include a compact quality review in the result: lint score, color count, "
        "issues, and ready-to-run fix operations. Set false to skip it on large "
        "canvases or rapid retries.",
    )


class PixelPoint(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: int = Field(..., ge=0, description="X coordinate (0 = left edge)")
    y: int = Field(..., ge=0, description="Y coordinate (0 = top edge)")
    color: str | None = Field(
        default=None, description="Color for this point; omit to use the batch default color"
    )


class Point2D(BaseModel):
    model_config = ConfigDict(extra="forbid")

    x: int = Field(..., description="X coordinate")
    y: int = Field(..., description="Y coordinate")


class ResultModel(BaseModel):
    """Base for every tool result payload published as an output schema."""

    model_config = ConfigDict(extra="forbid")


class SuggestedOp(ResultModel):
    """A ready-to-send operation that fixes an issue the review found."""

    op: str
    params: dict[str, Any] = Field(default_factory=dict)


class ReviewReport(ResultModel):
    """Compact quality review computed on the canvas a tool just edited."""

    score: int
    colors: int
    issues: list[str]
    suggest: list[SuggestedOp] | None = None


class CanvasResult(ResultModel):
    canvas: str


class PreviewCanvasResult(CanvasResult):
    preview: str | None = Field(
        default=None,
        description="Label of the changed region when preview_diff cropped the image.",
    )
    review: ReviewReport | None = Field(
        default=None,
        description="Lint score, color count, issues, and ready-to-run fix ops for the edited "
        "canvas; omitted for an empty canvas or when review=false.",
    )
