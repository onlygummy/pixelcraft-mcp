"""Server entry module: importing it registers every tool on the shared app.

`mcp` is the FastMCP instance from `pixelcraft_mcp.app`. Each tool module
registers its tools on that instance when imported, so this module imports
every `tools.*` module for the side effect and exposes the ready app.
"""

from __future__ import annotations

from pixelcraft_mcp.app import mcp
from pixelcraft_mcp.tools import (
    analysis,
    batch,
    canvas,
    craft,
    export,
    frames,
    inspection,
    projects,
    recipes,
    reference,
    registry,
    rig,
    shapes,
)

__all__ = ["mcp"]
