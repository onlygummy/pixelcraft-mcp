"""The pixel-art Agent Skill built from the shared guide and palette data."""

from __future__ import annotations

from fastmcp import Skill

from pixelcraft_mcp.data.guides import GUIDES
from pixelcraft_mcp.data.palettes import PALETTES

SKILL_NAME = "pixel-art"
SKILL_DESCRIPTION = (
    "Draw and animate pixel art on local PNG canvases with the pixelcraft-mcp tools: "
    "sprites, scenes, shading ramps, palettes, and rigged or frame animation."
)


def _palettes_markdown() -> str:
    """Render PALETTES as one reference file for the skill."""
    sections = []
    for name, data in PALETTES.items():
        colors = ", ".join(data["colors"])
        sections.append(f"## {name}\n\n{data['notes']}\n\nColors: {colors}")
    return "# Curated palettes\n\n" + "\n\n".join(sections) + "\n"


def build_skill() -> Skill:
    """Build the pixel-art skill from GUIDES and PALETTES, one source of truth."""
    files = {
        f"{topic}.md": text
        for topic, text in GUIDES.items()
        if topic != "workflow"
    }
    files["palettes.md"] = _palettes_markdown()
    return Skill(
        name=SKILL_NAME,
        description=SKILL_DESCRIPTION,
        instructions=GUIDES["workflow"],
        files=files,
    )
