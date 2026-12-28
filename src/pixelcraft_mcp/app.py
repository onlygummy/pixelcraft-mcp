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
pixelcraft-mcp draws pixel art onto ordinary PNG files on disk.
Read guide(topic='workflow') before starting a new piece; other topics cover
sizing, color, shading, dithering, materials, characters, scenes, and animation.
A few core workflow tools are always listed. For any other tool, call
search_tools with a short natural-language query to fetch its schema, then
invoke it directly or through call_tool. Use batch to send a whole drawing
stage in one call; operations run in order and share the canvas path. Use
draw_shape for geometric primitives and inspect_canvas for a combined palette
and canvas view, including optional pixel geometry measurements. Use
plan_frame_alignment to calculate frame shifts and compare_canvas to verify
edits between two PNG versions. Pass
preview=true to see the result; preview_diff=true implies preview and shows
only the changed region. Colors are hex (#1a1c2c), CSS names (crimson), or
transparent. File and folder names never contain spaces: use underscores and
name masters '<name>_<width>x<height>.png', scaled exports '<name>@<scale>x.png'.
Pass name= to create and export tools to build these names from a friendly base
name (spaces become '_' and the size or scale suffix is appended). When the
user has not chosen where files go, keep one work folder per piece: the master,
scaled PNG/GIF exports, spritesheet, and rig JSON in the folder root, and frame
PNGs in a 'frames' subfolder beside the master. If the user names any folder or
path, follow it exactly.
Tool failures return text starting with 'Error: '.
"""

# Keep the workflow's primary tools visible in every listing; low-level
# operations stay callable but are discovered on demand through search_tools.
CORE_TOOLS = [
    "guide",
    "palettes",
    "batch",
    "view_canvas",
    "canvas_info",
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
