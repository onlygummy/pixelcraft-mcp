"""Input and output for the unified shape drawing tool."""

from __future__ import annotations

from typing import Annotated, Literal

from pydantic import Field, RootModel

from pixelcraft_mcp.schemas.base import PreviewCanvasResult
from pixelcraft_mcp.schemas.canvas import DrawEllipseInput, DrawLineInput, DrawRectInput
from pixelcraft_mcp.schemas.craft import DrawCurveInput, DrawPolygonInput


class _Line(DrawLineInput):
    shape: Literal["line"]


class _Rect(DrawRectInput):
    shape: Literal["rect"]


class _Ellipse(DrawEllipseInput):
    shape: Literal["ellipse"]


class _Polygon(DrawPolygonInput):
    shape: Literal["polygon"]


class _Curve(DrawCurveInput):
    shape: Literal["curve"]


class DrawShapeInput(RootModel):
    """Select a shape and supply its drawing parameters."""

    root: Annotated[_Line | _Rect | _Ellipse | _Polygon | _Curve, Field(discriminator="shape")]


class DrawShapeResult(PreviewCanvasResult):
    """The selected drawing operation's payload, with its preview and review."""

    from_: str | None = Field(default=None, alias="from")
    to: str | None = None
    kind: str | None = None
    pixels_drawn: int | None = None
    line: str | None = None
    rect: str | None = None
    ellipse: str | None = None
    vertices: int | None = None
    color: str | None = None
    filled: bool | None = None

    @classmethod
    def __get_pydantic_json_schema__(cls, core_schema, handler):
        schema = handler(core_schema)
        props = schema.get("properties", {})
        if "from_" in props:
            props["from"] = props.pop("from_")
        return schema
