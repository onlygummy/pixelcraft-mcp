"""Bounded, data-only recipe registry contracts and MCP discovery schemas."""

from __future__ import annotations

from itertools import product
from typing import Annotated, Self

from pydantic import Field, StringConstraints, model_validator

from pixelcraft_mcp.schemas.base import ResultModel

Slug = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,62}$")]
RecipeId = Annotated[
    str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,62}/[a-z][a-z0-9_-]{0,62}$")
]
Revision = Annotated[str, StringConstraints(pattern=r"^(?:[0-9a-f]{40}|local-[0-9a-f]{64})$")]
Digest = Annotated[str, StringConstraints(pattern=r"^[0-9a-f]{64}$")]
Color = Annotated[str, StringConstraints(pattern=r"^#[0-9a-fA-F]{6}(?:[0-9a-fA-F]{2})?$")]
Glyph = Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9]$")]
ParameterMap = Annotated[dict[Slug, Slug], Field(max_length=8)]
Palette = Annotated[dict[Glyph, Color], Field(max_length=62)]
Rows = Annotated[
    list[Annotated[str, StringConstraints(min_length=1, max_length=128)]],
    Field(min_length=1, max_length=128),
]


class RecipeParameter(ResultModel):
    default: Slug
    options: list[Slug] = Field(min_length=1, max_length=8)

    @model_validator(mode="after")
    def validate_options(self) -> Self:
        if self.default not in self.options or len(set(self.options)) != len(self.options):
            raise ValueError("Parameter defaults must be present in unique options.")
        return self


class RecipeCanvas(ResultModel):
    width: int = Field(ge=1, le=128)
    height: int = Field(ge=1, le=128)


class RecipeMetadata(ResultModel):
    id: RecipeId
    category: Slug
    style: Slug = Field(description="Independent art style, e.g. chibi-pixel or classic-pixel")
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(min_length=1, max_length=500)
    tags: list[Slug] = Field(default_factory=list, max_length=16)
    version: int = Field(ge=1, le=2**31 - 1)
    canvas: RecipeCanvas
    parameters: dict[Slug, RecipeParameter] = Field(default_factory=dict, max_length=8)

    @model_validator(mode="after")
    def validate_category(self) -> Self:
        if self.id.split("/")[0] != self.category:
            raise ValueError("Recipe ID must begin with its category.")
        return self


class RecipeVariant(ResultModel):
    when: ParameterMap = Field(min_length=1)
    rows: Rows | None = None
    palette: Palette = Field(default_factory=dict)


class RecipeRenderData(ResultModel):
    rows: Rows
    palette: Palette
    variants: list[RecipeVariant] = Field(default_factory=list, max_length=128)


class RegistryRecipe(RecipeMetadata):
    reference: list[Annotated[str, StringConstraints(min_length=1, max_length=500)]] = Field(
        min_length=1, max_length=16
    )
    render: RecipeRenderData

    def select(self, supplied: dict[str, str]) -> dict[str, str]:
        values = {key: parameter.default for key, parameter in self.parameters.items()}
        for key, value in supplied.items():
            if key not in self.parameters or value not in self.parameters[key].options:
                raise ValueError(f"Invalid recipe parameter {key}={value!r}.")
            values[key] = value
        return values

    def resolve(self, values: dict[str, str]) -> tuple[list[str], dict[str, str]]:
        rows = self.render.rows
        palette = self.render.palette.copy()
        for variant in self.render.variants:
            if all(values.get(key) == value for key, value in variant.when.items()):
                if variant.rows is not None:
                    rows = variant.rows
                palette.update(variant.palette)
        return rows, palette

    @model_validator(mode="after")
    def validate_render(self) -> Self:
        for variant in self.render.variants:
            self.select(variant.when)
        combinations = 1
        for parameter in self.parameters.values():
            combinations *= len(parameter.options)
        if combinations > 128:
            raise ValueError("A recipe supports at most 128 parameter combinations.")
        for options in product(*(param.options for param in self.parameters.values())):
            values = dict(zip(self.parameters, options, strict=True))
            rows, palette = self.resolve(values)
            if len(rows) != self.canvas.height or any(
                len(row) != self.canvas.width for row in rows
            ):
                raise ValueError("Recipe grids must match the declared canvas dimensions.")
            if any(glyph != "." and glyph not in palette for row in rows for glyph in row):
                raise ValueError("Recipe grid contains an undefined glyph.")
            if not any(glyph != "." for row in rows for glyph in row):
                raise ValueError("Recipe grid must contain at least one pixel.")
        return self


class RecipeIndexEntry(RecipeMetadata):
    sha256: Digest


class RecipeIndex(ResultModel):
    version: int = Field(ge=1, le=1)
    recipes: list[RecipeIndexEntry] = Field(max_length=2000)

    @model_validator(mode="after")
    def unique_ids(self) -> Self:
        if len({entry.id for entry in self.recipes}) != len(self.recipes):
            raise ValueError("Recipe index contains duplicate IDs.")
        return self


class RecipeCategory(ResultModel):
    category: Slug
    count: int


class RecipeStyle(ResultModel):
    style: Slug
    count: int


class SearchRecipesInput(ResultModel):
    category: Slug | None = Field(default=None, description="Omit to list categories first")
    style: Slug | None = Field(
        default=None, description="Filter by art style after choosing a category"
    )
    query: str = Field(
        default="",
        max_length=120,
        description="Filter names, IDs, descriptions or tags within the category",
    )
    tags: list[Slug] = Field(default_factory=list, max_length=8)
    limit: int = Field(default=30, ge=1, le=100)
    revision: Revision | None = Field(
        default=None, description="Read categories from a pinned registry revision"
    )
    refresh: bool = Field(
        default=False, description="Refresh the GitHub index, falling back to cached data offline"
    )


class SearchRecipesResult(ResultModel):
    revision: Revision
    categories: list[RecipeCategory]
    styles: list[RecipeStyle]
    recipes: list[RecipeMetadata]
    total: int


class GetRecipeInput(ResultModel):
    id: RecipeId
    revision: Revision | None = Field(
        default=None, description="Pin to the revision returned by search_recipes"
    )


class GetRecipeResult(ResultModel):
    revision: Revision
    recipe: RegistryRecipe


class RegistrySelection(ResultModel):
    recipe_id: RecipeId
    registry_revision: Revision
    recipe_version: int = Field(ge=1)
    parameters: ParameterMap = Field(default_factory=dict)
