"""The pixel-art Agent Skill built from the shared guide and palette data."""

from __future__ import annotations

from fastmcp import Skill

from pixelcraft_mcp.data.guides import SKILL_NAME as SKILL_NAME
from pixelcraft_mcp.data.guides import skill_files
from pixelcraft_mcp.data.palettes import PALETTES


def _palettes_markdown() -> str:
    """Render PALETTES as one reference file for the skill."""
    sections = []
    for name, data in PALETTES.items():
        colors = ", ".join(data["colors"])
        sections.append(f"## {name}\n\n{data['notes']}\n\nColors: {colors}")
    return "# Curated palettes\n\n" + "\n\n".join(sections) + "\n"


def build_skill() -> Skill:
    """Build the pixel-art skill from the packaged markdown and palette data."""
    files = skill_files()
    # Palettes are still structured data for the palettes tool and apply_palette,
    # so render their reference text at startup instead of storing a second copy.
    files["references/palettes.md"] = _palettes_markdown()
    return Skill.from_files(files)
