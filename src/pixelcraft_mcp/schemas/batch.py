"""Schemas for the batch tool."""

from __future__ import annotations

from typing import Any, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_BATCH_OPS
from pixelcraft_mcp.schemas.base import PreviewCanvasResult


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


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class BatchResult(PreviewCanvasResult):
    ok: int
    pixels_changed: Optional[int] = None
    failed: Optional[List[str]] = None
