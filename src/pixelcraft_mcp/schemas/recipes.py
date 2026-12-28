"""Versioned, reusable sprite recipe and renderer contracts."""

from __future__ import annotations

from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pixelcraft_mcp.core.recipes import Blade, Material, RecipeLight
from pixelcraft_mcp.schemas.base import PreviewCanvasResult
from pixelcraft_mcp.schemas.registry import ParameterMap, RecipeId, RegistrySelection, Revision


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
    recipe_id: RecipeId | None = Field(
        default=None, description="Registry ID, e.g. human/male or sword/katana"
    )
    registry_revision: Revision | None = Field(
        default=None, description="Pin to the revision returned by search_recipes or get_recipe"
    )
    parameters: ParameterMap = Field(
        default_factory=dict, description="Registry parameter choices; see get_recipe"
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
        if sum(value is not None for value in (self.recipe, self.recipe_path, self.recipe_id)) != 1:
            raise ValueError("Provide exactly one of recipe, recipe_path, or recipe_id.")
        if self.recipe_id is None and self.registry_revision is not None:
            raise ValueError("registry_revision requires recipe_id.")
        if self.recipe is not None and self.parameters:
            raise ValueError("Registry parameters require recipe_id or a saved registry selection.")
        return self


class RenderSpriteResult(PreviewCanvasResult):
    width: int
    height: int
    recipe: SpriteRecipe | RegistrySelection = Field(
        description="Canonical recipe with defaults filled in"
    )
