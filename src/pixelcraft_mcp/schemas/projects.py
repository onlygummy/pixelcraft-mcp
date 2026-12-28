"""Input and result for importing loose assets into a project."""

from __future__ import annotations

from typing import Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pixelcraft_mcp.constants import MAX_FRAMES
from pixelcraft_mcp.schemas.base import ResultModel


class ImportProjectInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    source: str = Field(description="Existing master PNG to copy into the project")
    path: str | None = Field(default=None, description="Exact .pixelcraft output path")
    name: str | None = Field(default=None, description="Project name; defaults to the master stem")
    recipe_path: str | None = Field(default=None, description="Optional JSON recipe to embed")
    rig_path: str | None = Field(default=None, description="Optional existing rig JSON to embed")
    frame_paths: list[str] = Field(default_factory=list, max_length=MAX_FRAMES)
    durations_ms: list[int] | None = Field(
        default=None, description="One duration per imported frame"
    )
    overwrite: bool = Field(
        default=False, description="Replace an existing project and its contents"
    )


class ImportProjectResult(ResultModel):
    project: str
    width: int
    height: int
    has_rig: bool
    frames: int


class AnimationSource(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    project: str | None = Field(
        default=None, description="Read frames from this .pixelcraft project"
    )
    frame_paths: list[str] | None = Field(default=None, min_length=1, max_length=MAX_FRAMES)

    @model_validator(mode="after")
    def require_source(self) -> Self:
        if (self.project is None) == (self.frame_paths is None):
            raise ValueError("Provide exactly one of project or frame_paths.")
        return self
