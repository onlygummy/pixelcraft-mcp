"""Schemas for reference tools: palettes and the technique guide."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.data.guides import GUIDE_TOPICS
from pixelcraft_mcp.schemas.base import ResultModel


class PalettesInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    name: str | None = Field(
        default=None,
        description="Palette to fetch in full; omit to list all palettes with notes",
    )


class GuideInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    topic: str | None = Field(
        default=None,
        description=f"One of: {', '.join(GUIDE_TOPICS)}. Omit for the core workflow "
        "plus the topic list.",
    )


# ---------------------------------------------------------------------------
# Result payloads
# ---------------------------------------------------------------------------


class PaletteSummary(ResultModel):
    name: str
    size: int
    notes: str


class PalettesResult(ResultModel):
    palettes: list[PaletteSummary] | None = None
    tip: str | None = None
    name: str | None = None
    colors: list[str] | None = None
    notes: str | None = None
