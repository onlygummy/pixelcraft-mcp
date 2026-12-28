"""Versioned, reusable sprite recipe and renderer contracts."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pixelcraft_mcp.core.recipes import Blade, Material, RecipeLight
from pixelcraft_mcp.schemas.base import PreviewCanvasResult


class SpriteRecipe(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: Literal[1] = Field(default=1, description="Rendering rules version")
    template: Literal["sword"] = Field(default="sword", description="16x16 diagonal item template")
    blade: Blade = Field(default="straight", description="Blade silhouette")
    material: Material = Field(default="iron", description="Blade palette and surface accents")
    light: RecipeLight = Field(default="top_left", description="Side receiving the bright accent")


class RenderSpriteInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    recipe: SpriteRecipe | None = Field(default=None, description="Inline reusable recipe")
    recipe_path: str | None = Field(
        default=None,
        description="Path to a JSON recipe or a .pixelcraft project with a saved recipe",
    )
    path: str | None = Field(
        default=None, description="Exact .pixelcraft destination, or explicit .png for loose output"
    )
    name: str | None = Field(
        default=None, description="Friendly output name for the .pixelcraft project"
    )
    overwrite: bool = Field(
        default=False, description="Allow replacing the existing master and recipe"
    )
    preview: bool = Field(
        default=False, description="Include an enlarged image of the true-size PNG"
    )
    review: bool = Field(default=True, description="Include a compact quality review")

    @model_validator(mode="after")
    def require_recipe(self) -> Self:
        if (self.recipe is None) == (self.recipe_path is None):
            raise ValueError("Provide exactly one of recipe or recipe_path.")
        return self


class RenderSpriteResult(PreviewCanvasResult):
    width: int
    height: int
    recipe: SpriteRecipe = Field(description="Canonical recipe with defaults filled in")
