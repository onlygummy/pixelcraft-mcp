"""Render a ready-to-edit sprite from a versioned recipe."""

from __future__ import annotations

import asyncio
import json

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.core.recipe_registry import RecipeRegistry, render_registry_recipe
from pixelcraft_mcp.core.recipes import render_sword_v1
from pixelcraft_mcp.files import (
    canvas_exists,
    project_path,
    resolve_canvas,
    resolve_output,
    save_canvas,
)
from pixelcraft_mcp.preview import ToolResult, result
from pixelcraft_mcp.projects import PROJECT_SUFFIX, is_project, read_project, write_project
from pixelcraft_mcp.schemas import RenderSpriteInput, RenderSpriteResult, SpriteRecipe
from pixelcraft_mcp.schemas.registry import RegistrySelection


def _parse_selection(data: dict) -> SpriteRecipe | RegistrySelection:
    if "recipe_id" in data:
        return RegistrySelection.model_validate(data)
    return SpriteRecipe.model_validate(data)


def load_sprite_recipe(path: str) -> SpriteRecipe | RegistrySelection:
    if is_project(path):
        manifest, _ = read_project(project_path(path, must_exist=True))
        if manifest.recipe is None:
            raise ValueError("The source project has no saved recipe.")
        return _parse_selection(manifest.recipe)
    source = resolve_canvas(path, suffix=".json", must_exist=True)
    with source.open("rb") as recipe_file:
        data = recipe_file.read(4097)
    if len(data) > 4096:
        raise ValueError("Recipe JSON must be at most 4096 bytes.")
    selection = json.loads(data)
    if not isinstance(selection, dict):
        raise TypeError("Recipe JSON must be an object.")
    return _parse_selection(selection)


@tool(
    "render_sprite",
    RenderSpriteInput,
    title="Render Sprite from Recipe",
    result=RenderSpriteResult,
    idempotent=False,
    tags={"craft", "drawing"},
)
async def render_sprite(params: RenderSpriteInput) -> ToolResult:
    """Render a deterministic sprite from a reusable registry or legacy recipe.

    Search categories with search_recipes, then get_recipe for a full reference.
    Pass recipe_id, registry_revision and parameters to render a registry asset
    (e.g. human/male or sword/katana). The saved project records the exact
    revision and parameter values so the same sprite can be reproduced.

    Version 1 supports a diagonal sword with a straight or broad blade,
    wood, iron, or gold material, and top-left or bottom-right lighting.
    Pass a recipe object, JSON recipe path, or a project with an embedded recipe. Change the material
    while keeping the blade geometry, or change the light to relight it.

    Saves the transparent master and canonical recipe inside a .pixelcraft
    project. An explicit .png path selects the loose PNG workflow. Inspect the result with inspect_canvas, edit with batch,
    and upscale with export_png. Existing outputs require overwrite=true.
    """
    if params.recipe_id is not None:
        revision, registered = await asyncio.to_thread(
            RecipeRegistry.from_environment().get, params.recipe_id, params.registry_revision
        )
        img, values = render_registry_recipe(registered, params.parameters)
        recipe: SpriteRecipe | RegistrySelection = RegistrySelection(
            recipe_id=registered.id,
            registry_revision=revision,
            recipe_version=registered.version,
            parameters=values,
        )
    else:
        saved = load_sprite_recipe(params.recipe_path) if params.recipe_path else params.recipe
        assert saved is not None
        if isinstance(saved, RegistrySelection):
            revision, registered = await asyncio.to_thread(
                RecipeRegistry.from_environment().get, saved.recipe_id, saved.registry_revision
            )
            if registered.version != saved.recipe_version:
                raise ValueError("Stored recipe version does not match the pinned definition.")
            img, values = render_registry_recipe(registered, saved.parameters | params.parameters)
            recipe = RegistrySelection(
                recipe_id=registered.id,
                registry_revision=revision,
                recipe_version=registered.version,
                parameters=values,
            )
        else:
            if params.parameters:
                raise ValueError("Legacy recipes do not accept registry parameters.")
            recipe = saved
            img = render_sword_v1(recipe.blade, recipe.material, recipe.light)

    ext = ".png" if params.path is not None and not is_project(params.path) else PROJECT_SUFFIX
    path = resolve_output(
        params.path,
        params.name,
        source=None,
        tag=f"_{img.width}x{img.height}" if ext == ".png" else "",
        ext=ext,
    )
    if canvas_exists(path) and not params.overwrite:
        raise ValueError(
            f"'{path}' already exists. Pass overwrite=true to replace it, or choose a different path."
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    if is_project(path):
        write_project(path, canvas=img, recipe=recipe.model_dump())
    else:
        save_canvas(path, img)
    return result(
        {
            "canvas": str(path),
            "width": img.width,
            "height": img.height,
            "recipe": recipe.model_dump(),
        },
        img,
        params,
    )
