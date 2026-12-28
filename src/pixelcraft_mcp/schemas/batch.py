"""Schemas for the batch tool."""

from __future__ import annotations

from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pixelcraft_mcp.constants import MAX_BATCH_OPS, MAX_DIM, MAX_FRAMES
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


class FrameShift(BaseModel):
    model_config = ConfigDict(extra="forbid")

    frame_index: int = Field(ge=0, lt=MAX_FRAMES, description="Zero-based embedded frame index")
    dx: int = Field(ge=-MAX_DIM, le=MAX_DIM, description="Horizontal shift; positive goes right")
    dy: int = Field(ge=-MAX_DIM, le=MAX_DIM, description="Vertical shift; positive goes down")


class AppliedFrameShift(FrameShift):
    clipped_pixels: int


class BatchInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    path: str = Field(
        ..., description="Master .pixelcraft project or legacy .png path shared by all operations"
    )
    operations: list[BatchOperation] | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_BATCH_OPS,
        description=f"Operations to run in order (1-{MAX_BATCH_OPS})",
    )
    frame_index: int | None = Field(
        default=None,
        ge=0,
        lt=MAX_FRAMES,
        description="Apply operations to this existing embedded frame instead of the master",
    )
    frame_shifts: list[FrameShift] | None = Field(
        default=None,
        min_length=1,
        max_length=MAX_FRAMES,
        description="Approved offsets from plan_frame_alignment, applied in one atomic project save",
    )
    project_revision: str | None = Field(
        default=None,
        pattern=r"^[0-9a-f]{64}$",
        description="Revision returned by plan_frame_alignment; required with frame_shifts",
    )
    allow_clipping: bool = Field(
        default=False,
        description="Allow frame_shifts to cut off visible pixels",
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
        description="Implies preview=true and shows only the region the whole batch changed",
    )
    review: bool = Field(
        default=True,
        description="Include a compact quality review of the final canvas: lint score, color "
        "count, issues, and ready-to-run fix operations. Set false to skip it.",
    )

    @model_validator(mode="after")
    def validate_mode(self) -> Self:
        if (self.operations is None) == (self.frame_shifts is None):
            raise ValueError("Provide either operations or frame_shifts.")
        if self.frame_shifts is not None:
            if self.project_revision is None:
                raise ValueError(
                    "frame_shifts requires project_revision from plan_frame_alignment."
                )
            if self.frame_index is not None or self.preview or self.preview_diff:
                raise ValueError("frame_shifts cannot be combined with frame_index or preview.")
            if len({shift.frame_index for shift in self.frame_shifts}) != len(self.frame_shifts):
                raise ValueError("frame_shifts must use each frame index at most once.")
        elif self.allow_clipping or self.project_revision is not None:
            raise ValueError("allow_clipping and project_revision apply only to frame_shifts.")
        return self


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class BatchResult(PreviewCanvasResult):
    ok: int
    frame_index: int | None = None
    duration_ms: int | None = None
    frame_shifts: list[AppliedFrameShift] | None = None
    pixels_changed: int | None = None
    failed: list[str] | None = None
