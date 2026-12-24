"""The FastMCP application instance and the decorator every tool uses.

`tool()` replaces the repeated `@mcp.tool(name=..., annotations={...})` block:
it registers the MCP schema from the decorated function itself, wraps it so an
exception becomes the documented "Error: ..." string instead of a protocol
error, and records the tool in BATCH_OPS when batch may run it.
"""

from __future__ import annotations

import functools
import inspect
from typing import Any, Awaitable, Callable, TypeVar, get_type_hints

from fastmcp import FastMCP
from pydantic import BaseModel

from pixelcraft_mcp.preview import error_text
from pixelcraft_mcp.version import package_version

mcp = FastMCP("pixelcraft_mcp", version=package_version())

# Batch-eligible operations: tool name (also the op name used in batch)
# -> (input model, undecorated implementation that raises on failure).
BATCH_OPS: dict[str, tuple[type[BaseModel], Callable[..., Awaitable[Any]]]] = {}

F = TypeVar("F", bound=Callable[..., Awaitable[Any]])


def tool(
    name: str,
    model: type[BaseModel],
    *,
    title: str,
    read_only: bool = False,
    destructive: bool = True,
    idempotent: bool = True,
    batch: bool = False,
) -> Callable[[F], F]:
    """Register an async pixel tool that takes one Pydantic model argument."""

    def decorator(fn: F) -> F:
        # str for tools that promise text only (drives the MCP outputSchema),
        # Any for tools that may also return an image.
        return_annotation = get_type_hints(fn).get("return", Any)

        @functools.wraps(fn)
        async def guarded(params: Any) -> Any:
            try:
                return await fn(params)
            except Exception as exc:
                return error_text(exc)

        # The wrapper takes over error handling only; keep the schema identical
        # to the declared signature (params: <Model>) -> <return annotation>.
        guarded.__annotations__ = {"params": model, "return": return_annotation}
        guarded.__signature__ = inspect.Signature(
            [inspect.Parameter("params", inspect.Parameter.POSITIONAL_OR_KEYWORD, annotation=model)],
            return_annotation=return_annotation,
        )
        if batch:
            BATCH_OPS[name] = (model, fn)
        registered = mcp.tool(
            name=name,
            annotations={
                "title": title,
                "readOnlyHint": read_only,
                "destructiveHint": destructive,
                "idempotentHint": idempotent,
                "openWorldHint": False,
            },
        )(guarded)
        return registered  # type: ignore[return-value]

    return decorator
