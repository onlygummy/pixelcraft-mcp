"""Reference knowledge tools: curated palettes and the technique guide."""

from __future__ import annotations

from pixelcraft_mcp.app import tool
from pixelcraft_mcp.data.guides import GUIDE_TOPICS, GUIDES
from pixelcraft_mcp.data.palettes import PALETTES
from pixelcraft_mcp.preview import ToolResult, text_result
from pixelcraft_mcp.schemas import GuideInput, PalettesInput, PalettesResult


@tool(
    "palettes",
    PalettesInput,
    title="Curated Palettes",
    result=PalettesResult,
    read_only=True,
    destructive=False,
    tags={"craft", "reference"},
)
async def palettes(params: PalettesInput) -> ToolResult:
    """Fetch battle-tested pixel-art palettes instead of inventing colors.

    Without a name: lists every palette with its character notes. With a name:
    returns the full color list, ready to draw with and to pass to
    apply_palette. These sets are pre-harmonized — any two colors in one
    palette look good together. Returns JSON. On failure returns "Error: ...".
    """
    if params.name is None:
        return text_result(
            {
                "palettes": [
                    {"name": name, "size": len(data["colors"]), "notes": data["notes"]}
                    for name, data in PALETTES.items()
                ],
                "tip": "Fetch one by name, or build custom ramps with build_ramp.",
            }
        )
    data = PALETTES.get(params.name.lower())
    if data is None:
        raise ValueError(f"unknown palette '{params.name}'. Available: {', '.join(PALETTES)}.")
    return text_result({"name": params.name.lower(), **data})


@tool(
    "guide",
    GuideInput,
    title="Pixel Art Guide",
    read_only=True,
    destructive=False,
    tags={"craft", "reference"},
)
async def guide(params: GuideInput) -> str:
    """Get the pixel-art playbook — concrete technique recipes that map
    directly onto this server's tools.

    ALWAYS read topic 'workflow' before starting a new piece; it is the
    staged process (size -> palette -> silhouette -> flats -> shading ->
    details -> finish) that separates good sprites from mush. Other topics:
    'sizing' (canvas size table), 'color' (ramp discipline), 'shading' (light
    and form), 'dithering', 'materials' (metal/glass/wood/fire/...),
    'characters', 'scenes', 'animation' (rig one sprite, generate the frames —
    read before animating anything). On failure returns "Error: ...".
    """
    if params.topic is None:
        return (
            GUIDES["workflow"]
            + "\n\nOther topics: "
            + ", ".join(t for t in GUIDE_TOPICS if t != "workflow")
        )
    topic = params.topic.lower()
    if topic not in GUIDES:
        raise ValueError(f"unknown topic '{params.topic}'. Available: {', '.join(GUIDE_TOPICS)}.")
    return GUIDES[topic]
