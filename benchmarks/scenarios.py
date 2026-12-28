"""Hand-authored golden-path scenarios for pixelcraft-mcp quality/regression benchmark.

Each scenario drives a sequence of tool calls that represents "good usage" of
the server and produces an artifact. The quality runner then collects lint /
style_report / check_loop metrics and compares them against thresholds.

No AI model is required: scenarios are deterministic tool-call sequences.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from benchmarks.harness import call_on, structured
from pixelcraft_mcp.data.palettes import PALETTES


@dataclass
class Scenario:
    id: str
    category: str
    description: str
    run: Callable[[Any, Path], Awaitable[Path]]
    thresholds: dict[str, Any] = field(default_factory=dict)
    frame_paths: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


async def _create(client, canvas: Path, w: int, h: int) -> None:
    await call_on(client, "create_canvas", {"path": str(canvas), "width": w, "height": h})


# ---------------------------------------------------------------------------
# Module-global current scenario (used by run_animation_bob to stash frame paths)
# ---------------------------------------------------------------------------

_CURRENT_SCENARIO: Scenario | None = None


# ---------------------------------------------------------------------------
# Scenarios
# ---------------------------------------------------------------------------


async def run_simple_gem(client, d: Path) -> Path:
    canvas = d / "gem_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "paint_grid",
        {
            "path": str(canvas),
            "x": 4,
            "y": 2,
            "rows": ["..XX..", ".XXXX.", "XXXXXX", "XXXXXX", ".XXXX.", "..XX.."],
            "legend": {"X": "#c22e2e"},
        },
    )
    await call_on(
        client, "shade_region", {"path": str(canvas), "mode": "sphere", "light": "top_left"}
    )
    await call_on(client, "outline_sprite", {"path": str(canvas), "mode": "selective"})
    return canvas


async def run_simple_apple(client, d: Path) -> Path:
    canvas = d / "apple_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "paint_grid",
        {
            "path": str(canvas),
            "x": 3,
            "y": 3,
            "rows": ["..XXX.", ".XXXXX", "XXXXXX", "XXXXXX", ".XXXXX", "..XXX."],
            "legend": {"X": "#e43b44"},
        },
    )
    await call_on(
        client, "shade_region", {"path": str(canvas), "mode": "sphere", "light": "top_left"}
    )
    await call_on(client, "outline_sprite", {"path": str(canvas), "mode": "selective"})
    return canvas


async def run_shading_sphere(client, d: Path) -> Path:
    canvas = d / "sphere_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "draw_ellipse",
        {
            "path": str(canvas),
            "x": 2,
            "y": 2,
            "width": 12,
            "height": 12,
            "color": "#3a89c9",
            "filled": True,
        },
    )
    await call_on(
        client, "shade_region", {"path": str(canvas), "mode": "sphere", "light": "top_left"}
    )
    return canvas


async def run_shading_bevel(client, d: Path) -> Path:
    canvas = d / "bevel_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "draw_rect",
        {
            "path": str(canvas),
            "x": 2,
            "y": 2,
            "width": 12,
            "height": 12,
            "color": "#8b5a2b",
            "filled": True,
        },
    )
    await call_on(
        client,
        "shade_region",
        {"path": str(canvas), "mode": "bevel", "light": "top_left", "levels": 2},
    )
    return canvas


async def run_character_small(client, d: Path) -> Path:
    canvas = d / "char_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "paint_grid",
        {
            "path": str(canvas),
            "x": 4,
            "y": 1,
            "rows": [
                "..HH..",
                ".HHHH.",
                "..HH..",
                ".BBBB.",
                "BBBBBB",
                ".BBBB.",
                "..LL..",
                "..LL..",
            ],
            "legend": {"H": "#f9c22e", "B": "#3a89c9", "L": "#8b5a2b"},
        },
    )
    await call_on(
        client, "shade_region", {"path": str(canvas), "mode": "form", "light": "top_left"}
    )
    await call_on(client, "outline_sprite", {"path": str(canvas), "mode": "selective"})
    return canvas


async def run_gradient_sky(client, d: Path) -> Path:
    canvas = d / "sky_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "draw_gradient",
        {
            "path": str(canvas),
            "x": 0,
            "y": 0,
            "width": 16,
            "height": 16,
            "colors": ["#1a1c2c", "#5b6ee1", "#f9c22e"],
            "kind": "linear",
            "angle_deg": 90,
            "dither": "bayer4",
        },
    )
    return canvas


async def run_mirror_symmetry(client, d: Path) -> Path:
    canvas = d / "sym_16x16.png"
    await _create(client, canvas, 16, 16)
    # draw left half only
    await call_on(
        client,
        "paint_grid",
        {
            "path": str(canvas),
            "x": 0,
            "y": 2,
            "rows": ["X....", "XX...", "XXX..", "XX...", "X...."],
            "legend": {"X": "#c22e2e"},
        },
    )
    await call_on(client, "mirror_canvas", {"path": str(canvas), "direction": "left_to_right"})
    return canvas


async def run_outline_sprite(client, d: Path) -> Path:
    canvas = d / "outlined_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "draw_rect",
        {
            "path": str(canvas),
            "x": 4,
            "y": 4,
            "width": 8,
            "height": 8,
            "color": "#f9c22e",
            "filled": True,
        },
    )
    await call_on(
        client, "outline_sprite", {"path": str(canvas), "mode": "solid", "color": "#1a1c2c"}
    )
    return canvas


async def run_palette_snap(client, d: Path) -> Path:
    canvas = d / "palette_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "draw_rect",
        {
            "path": str(canvas),
            "x": 2,
            "y": 2,
            "width": 12,
            "height": 12,
            "color": "#ff3344",
            "filled": True,
        },
    )
    await call_on(
        client, "apply_palette", {"path": str(canvas), "palette": PALETTES["pico8"]["colors"]}
    )
    return canvas


async def run_finish_piece(client, d: Path) -> Path:
    canvas = d / "finished_16x16.png"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "paint_grid",
        {
            "path": str(canvas),
            "x": 2,
            "y": 2,
            "rows": ["XXXX", "X..X", "X..X", "XXXX"],
            "legend": {"X": "#c22e2e"},
        },
    )
    out = d / "finished@4x.png"
    await call_on(
        client,
        "finish_piece",
        {
            "path": str(canvas),
            "outline": "selective",
            "lint_fix": True,
            "spaa": True,
            "export_path": str(out),
            "export_scale": 4,
        },
    )
    return canvas


async def run_animation_bob(client, d: Path) -> Path:
    canvas = d / "sprite.png"
    rig = d / "sprite_rig.json"
    await _create(client, canvas, 16, 16)
    await call_on(
        client,
        "draw_rect",
        {
            "path": str(canvas),
            "x": 5,
            "y": 5,
            "width": 6,
            "height": 6,
            "color": "crimson",
            "filled": True,
        },
    )
    await call_on(
        client,
        "define_rig",
        {
            "rig_path": str(rig),
            "source": str(canvas),
            "parts": [{"name": "body", "x": 5, "y": 5, "width": 6, "height": 6}],
            "preview": False,
        },
    )
    out_dir = d / "frames"
    res = await call_on(
        client,
        "render_motion",
        {"rig_path": str(rig), "motion": "bob", "out_dir": str(out_dir), "preview": False},
    )
    payload = structured(res)
    frame_paths = payload.get("frame_paths", []) if payload else []
    # store on a global-ish via closure: return canvas; frame paths kept in scenario instance by runner
    scen = _CURRENT_SCENARIO
    if scen is not None:
        scen.frame_paths = list(frame_paths)
    return canvas


def build_scenarios() -> list[Scenario]:
    global _CURRENT_SCENARIO
    items = [
        Scenario(
            "simple_gem_16x16",
            "simple",
            "16x16 gem with sphere shading + outline",
            run_simple_gem,
            {"lint_score_min": 70, "colors_max": 12, "strays_max": 5, "outline_coverage_min": 0.5},
        ),
        Scenario(
            "simple_apple_16x16",
            "simple",
            "16x16 apple with sphere shading + outline",
            run_simple_apple,
            {"lint_score_min": 70, "colors_max": 12, "strays_max": 5, "outline_coverage_min": 0.5},
        ),
        Scenario(
            "shading_sphere_16x16",
            "shading",
            "sphere shading on a circle",
            run_shading_sphere,
            {"lint_score_min": 60, "colors_max": 12, "strays_max": 10},
        ),
        Scenario(
            "shading_bevel_16x16",
            "shading",
            "bevel shading on a rect",
            run_shading_bevel,
            {"lint_score_min": 60, "colors_max": 12, "strays_max": 10},
        ),
        Scenario(
            "character_small_16x16",
            "character",
            "small character with form shading + outline",
            run_character_small,
            {"lint_score_min": 60, "colors_max": 16, "strays_max": 10, "outline_coverage_min": 0.4},
        ),
        Scenario(
            "gradient_sky_16x16",
            "gradient",
            "dithered sky gradient",
            run_gradient_sky,
            {"lint_score_min": 50, "colors_max": 16, "strays_max": 20},
        ),
        Scenario(
            "mirror_symmetry_16x16",
            "symmetry",
            "mirror left half",
            run_mirror_symmetry,
            {"lint_score_min": 60, "colors_max": 8, "strays_max": 5},
        ),
        Scenario(
            "outline_sprite_16x16",
            "drawing",
            "solid outline on a rect",
            run_outline_sprite,
            {"lint_score_min": 70, "colors_max": 4, "strays_max": 2, "outline_coverage_min": 0.8},
        ),
        Scenario(
            "palette_snap_16x16",
            "editing",
            "snap colors to pico8",
            run_palette_snap,
            {"lint_score_min": 60, "colors_max": 16, "strays_max": 5},
        ),
        Scenario(
            "finish_piece_16x16",
            "finish",
            "full finish_piece pipeline",
            run_finish_piece,
            {"lint_score_min": 70, "colors_max": 16, "strays_max": 5},
        ),
        Scenario(
            "animation_bob_16x16",
            "animation",
            "bob motion on rigged sprite",
            run_animation_bob,
            {"loop_seam_eq": "clean"},
        ),
    ]
    return items


def set_current_scenario(s: Scenario) -> None:
    global _CURRENT_SCENARIO
    _CURRENT_SCENARIO = s
