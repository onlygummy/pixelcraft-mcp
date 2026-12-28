"""Draw any of the supported geometric primitives through one tool."""

from __future__ import annotations

from pixelcraft_mcp.app import BATCH_OPS, tool
from pixelcraft_mcp.preview import ToolResult
from pixelcraft_mcp.schemas import DrawShapeInput, DrawShapeResult


@tool(
    "draw_shape",
    DrawShapeInput,
    title="Draw Shape",
    result=DrawShapeResult,
    batch=True,
    tags={"drawing"},
)
async def draw_shape(params: DrawShapeInput) -> ToolResult:
    """Draw a line, rectangle, ellipse, polygon, or Bézier curve on a canvas.

    Use shape=line for a stroke, rect or ellipse for a filled or outlined
    shape, polygon for an angular silhouette, or curve for an organic
    contour. Equal ellipse width and height give a circle. For a cubic Bézier,
    supply both cx2 and cy2 in addition to the first control point.

    Use the same shape parameters in batch and omit path there. The result
    includes the selected shape's drawing details and supports preview,
    preview_diff, and review.
    """
    shape = params.root
    _, draw = BATCH_OPS[f"draw_{shape.shape}"]
    return await draw(shape)
