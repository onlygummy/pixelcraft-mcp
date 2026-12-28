"""MCP discovery for the GitHub-hosted sprite recipe library."""

from __future__ import annotations

import asyncio
from collections import Counter

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.core.recipe_registry import RecipeRegistry
from pixelcraft_mcp.preview import ToolResult, text_result
from pixelcraft_mcp.schemas.registry import (
    GetRecipeInput,
    GetRecipeResult,
    RecipeCategory,
    RecipeMetadata,
    RecipeStyle,
    SearchRecipesInput,
    SearchRecipesResult,
)


@tool(
    "search_recipes",
    SearchRecipesInput,
    title="Search Sprite Recipes",
    result=SearchRecipesResult,
    read_only=True,
    destructive=False,
    tags={"reference", "craft"},
)
async def search_recipes(params: SearchRecipesInput) -> ToolResult:
    """Find sprite recipe categories first, then search within a category.

    Call with no category to list the available categories and counts. Pass
    category (human, sword, or any discovered category) to discover its styles.
    Filter with style (e.g. chibi-pixel), optional query/tags,
    and limit to list matching recipe IDs and compact metadata. Use get_recipe
    to read one full definition as a drawing reference, or render_sprite with
    recipe_id and registry_revision to create its sprite. The catalog is read
    from the public GitHub repository and cached locally for offline searches.
    """
    revision, index = await asyncio.to_thread(
        RecipeRegistry.from_environment().snapshot, params.revision, refresh=params.refresh
    )
    counts = Counter(
        entry.category
        for entry in index.recipes
        if params.style is None or entry.style == params.style
    )
    categories = [
        RecipeCategory(category=name, count=count) for name, count in sorted(counts.items())
    ]
    query = params.query.strip().casefold()
    matches = []
    styles = []
    if params.category is not None:
        style_counts = Counter(
            entry.style for entry in index.recipes if entry.category == params.category
        )
        styles = [
            RecipeStyle(style=name, count=count) for name, count in sorted(style_counts.items())
        ]
        for entry in index.recipes:
            if (
                entry.category != params.category
                or (params.style is not None and entry.style != params.style)
                or not set(params.tags) <= set(entry.tags)
            ):
                continue
            haystack = " ".join(
                [entry.id, entry.name, entry.description, entry.style, *entry.tags]
            ).casefold()
            if all(word in haystack for word in query.split()):
                matches.append(RecipeMetadata.model_validate(entry.model_dump(exclude={"sha256"})))
    elif query:
        categories = [category for category in categories if query in category.category]
    return text_result(
        {
            "revision": revision,
            "categories": [category.model_dump() for category in categories[: params.limit]],
            "styles": [style.model_dump() for style in styles[: params.limit]],
            "recipes": [entry.model_dump() for entry in matches[: params.limit]],
            "total": len(matches) if params.category is not None else len(categories),
        }
    )


@tool(
    "get_recipe",
    GetRecipeInput,
    title="Get Sprite Recipe Reference",
    result=GetRecipeResult,
    read_only=True,
    destructive=False,
    tags={"reference", "craft"},
)
async def get_recipe(params: GetRecipeInput) -> ToolResult:
    """Read a complete recipe by category/name (e.g. human/male or sword/katana).

    Copy the revision from search_recipes to reproduce that catalog snapshot.
    Returns drawing reference guidance, parameters, canvas and declarative
    pixel grid/palettes, without creating an image or executing any recipe code.
    """
    revision, recipe = await asyncio.to_thread(
        RecipeRegistry.from_environment().get, params.id, params.revision
    )
    return text_result({"revision": revision, "recipe": recipe.model_dump()})
