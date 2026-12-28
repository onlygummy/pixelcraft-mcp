"""The FastMCP application instance and the decorator every tool uses.

`tool()` replaces the repeated `@mcp.tool(name=..., annotations={...})` block:
it registers the MCP schema from the decorated function itself, wraps it so an
exception becomes the documented "Error: ..." string instead of a protocol
error, and records the tool in BATCH_OPS when batch may run it.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Awaitable, Callable
from typing import Any, TypeVar, cast

from fastmcp import FastMCP
from fastmcp.server.transforms.search import (
    BM25SearchTransform,
    serialize_tools_for_output_markdown,
)
from fastmcp.skills.provider import SkillCatalogProvider
from pydantic import BaseModel

from pixelcraft_mcp.preview import error_result
from pixelcraft_mcp.skills import build_skill
from pixelcraft_mcp.version import package_version

INSTRUCTIONS = """\
Pixelcraft keeps new work in a .pixelcraft project. One project holds the latest
master canvas, an optional sprite recipe and rig, and one ordered animation.
Read guide(topic='workflow') before starting a new piece. Discover search_recipes
with search_tools; list categories first, discover/filter styles within a category,
select a recipe with get_recipe, and
pass recipe_id and registry_revision to render_sprite for a pinned project.
Legacy inline sword recipes still work. Or start a batch with create_canvas
and an explicit .pixelcraft path for a custom sprite. Use import_project to
migrate loose PNGs, a recipe, a rig, or frames without changing the source files.

Inspect the same path with inspect_canvas, edit it with batch and draw_shape,
then use finish_piece or export_png when explicitly exporting a PNG.
Batch operations share the project path. Preview and inspection do not create
output files. Define a rig with the project as source, then use render_motion
with project to embed frames. Select an embedded frame in inspect_canvas
or batch with frame_index. Review offsets from plan_frame_alignment, then
apply approved offsets in one batch with frame_shifts and project_revision. Pass project to
view_frames, check_loop,
export_gif, or export_spritesheet. Use compare_canvas for before/after versions
and search_tools to discover additional tools. Regular tools take params.

Legacy PNG masters, rig JSON files, and loose frame paths remain supported.
Use underscores in paths. Name exported PNGs or GIFs '<name>@<scale>x' and
sheets '<name>_sheet.png' when the user has not picked a name.
Tool failures return text starting with 'Error: '.
"""

# Keep the workflow's primary tools visible in every listing; low-level
# operations stay callable but are discovered on demand through search_tools.
CORE_TOOLS = [
    "guide",
    "palettes",
    "batch",
    "render_sprite",
    "inspect_canvas",
    "lint",
    "finish_piece",
    "define_rig",
    "render_motion",
    "check_loop",
    "export_png",
    "export_gif",
    "export_spritesheet",
]

mcp = FastMCP(
    "pixelcraft_mcp",
    version=package_version(),
    instructions=INSTRUCTIONS,
    description="Local pixel art MCP server: create, draw, view, and export sprites, GIFs, and spritesheets on plain PNG files.",
    website_url="https://github.com/onlygummy/pixelcraft-mcp",
    providers=[SkillCatalogProvider([build_skill()])],
)
mcp.add_transform(
    BM25SearchTransform(
        max_results=5,
        always_visible=CORE_TOOLS,
        search_result_serializer=serialize_tools_for_output_markdown,
    )
)

# Batch-eligible operations: tool name (also the op name used in batch)
# -> (input model, undecorated implementation that raises on failure).
BATCH_OPS: dict[str, tuple[type[BaseModel], Callable[..., Awaitable[Any]]]] = {}

F = TypeVar("F", bound=Callable[..., Awaitable[Any]])


def tool(
    name: str,
    model: type[BaseModel],
    *,
    title: str,
    result: type[BaseModel] | None = None,
    read_only: bool = False,
    destructive: bool = True,
    idempotent: bool = True,
    batch: bool = False,
    tags: set[str] | None = None,
) -> Callable[[F], F]:
    """Register an async pixel tool that takes one Pydantic model argument.

    `result` is the pydantic result model FastMCP turns into the MCP
    outputSchema; omit it for prose-only tools, whose output is a plain string
    wrapped as `{"result": ...}`. Tool bodies return a ToolResult envelope and
    raise on failure. Tags group tools by capability for visibility and
    discovery.
    """

    def decorator(fn: F) -> F:
        # A pydantic result model drives the outputSchema; None means prose.
        return_annotation: Any = result if result is not None else str

        @functools.wraps(fn)
        async def guarded(params: Any) -> Any:
            try:
                return await fn(params)
            # Error contract: any tool failure becomes the "Error: ..." result.
            except Exception as exc:  # noqa: BLE001
                return error_result(exc)

        # The wrapper takes over error handling only; keep the schema identical
        # to the declared signature (params: <Model>) -> <return annotation>.
        # functools.wraps types `guarded` as _Wrapped, which hides function
        # dunders like __signature__ from the type checker, so set them via Any.
        wrapped: Any = guarded
        wrapped.__annotations__ = {"params": model, "return": return_annotation}
        wrapped.__signature__ = inspect.Signature(
            [
                inspect.Parameter(
                    "params", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=model
                )
            ],
            return_annotation=return_annotation,
        )
        if batch:
            BATCH_OPS[name] = (model, fn)
        registered = mcp.tool(
            name=name,
            title=title,
            tags=tags,
            annotations={
                "readOnlyHint": read_only,
                "destructiveHint": destructive,
                "idempotentHint": idempotent,
                "openWorldHint": False,
            },
        )(guarded)
        # FastMCP returns the registered function; keep the declared callable type.
        return cast(F, registered)

    return decorator
