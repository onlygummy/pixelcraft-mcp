"""Curated, pre-harmonized pixel-art palettes."""

from __future__ import annotations

from typing import TypedDict


class Palette(TypedDict):
    colors: list[str]
    notes: str


PALETTES: dict[str, Palette] = {
    "sweetie16": {
        "colors": [
            "#1a1c2c",
            "#5d275d",
            "#b13e53",
            "#ef7d57",
            "#ffcd75",
            "#a7f070",
            "#38b764",
            "#257179",
            "#29366f",
            "#3b5dc9",
            "#41a6f6",
            "#73eff7",
            "#f4f4f4",
            "#94b0c2",
            "#566c86",
            "#333c57",
        ],
        "notes": "Balanced modern 16 — good default for characters and scenes; "
        "#1a1c2c is a great universal outline/shadow color.",
    },
    "pico8": {
        "colors": [
            "#000000",
            "#1d2b53",
            "#7e2553",
            "#008751",
            "#ab5236",
            "#5f574f",
            "#c2c3c7",
            "#fff1e8",
            "#ff004d",
            "#ffa300",
            "#ffec27",
            "#00e436",
            "#29adff",
            "#83769c",
            "#ff77a8",
            "#ffcaaa",
        ],
        "notes": "Punchy arcade 16 — bold saturated sprites, retro game feel; "
        "weak at subtle gradients.",
    },
    "dawnbringer16": {
        "colors": [
            "#140c1c",
            "#442434",
            "#30346d",
            "#4e4a4e",
            "#854c30",
            "#346524",
            "#d04648",
            "#757161",
            "#597dce",
            "#d27d2c",
            "#8595a1",
            "#6daa2c",
            "#d2aa99",
            "#6dc2ca",
            "#dad45e",
            "#deeed6",
        ],
        "notes": "Muted, painterly 16 — earthy fantasy scenes, medieval subjects; "
        "colors are pre-harmonized to mix well.",
    },
    "slso8": {
        "colors": [
            "#0d2b45",
            "#203c56",
            "#544e68",
            "#8d697a",
            "#d08159",
            "#ffaa5e",
            "#ffd4a3",
            "#ffecd6",
        ],
        "notes": "A single 8-step warm-light/cool-shadow ramp — sunsets, "
        "atmospheric scenes, monochromatic studies. Use as-is for "
        "dramatic lighting.",
    },
    "nes": {
        "colors": [
            "#000000",
            "#fcfcfc",
            "#f8f8f8",
            "#bcbcbc",
            "#7c7c7c",
            "#a40000",
            "#f83800",
            "#e45c10",
            "#ac7c00",
            "#00b800",
            "#00a800",
            "#008888",
            "#0078f8",
            "#0000fc",
            "#6844fc",
            "#d800cc",
            "#f878f8",
        ],
        "notes": "NES-flavored subset — authentic 8-bit look; pair max 3 colors "
        "+ transparent per sprite for true hardware feel.",
    },
}
