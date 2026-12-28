"""Render reproducible sprite recipes and compare them with reviewable golden PNGs."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path
from tempfile import mkdtemp

from fastmcp import Client
from PIL import Image

from benchmarks.harness import call_on, structured
from pixelcraft_mcp.imageops import changed_mask
from pixelcraft_mcp.server import mcp

_ROOT = Path(__file__).resolve().parent
_BASELINE = _ROOT / "baselines" / "sprite_recipes_v1"
_MATERIALS = ("wood", "iron", "gold")
_SIZE = (16, 16)
_EXPECTED_BOUNDS = (1, 1, 15, 15)


def _open(path: Path) -> Image.Image:
    with Image.open(path) as img:
        return img.convert("RGBA")


async def _render_case(client: Client, out: Path, material: str, template: dict) -> dict:
    recipe = {**template, "material": material}
    output = out / f"sword_{material}_16x16.png"
    repeat = out / f"sword_{material}_repeat_16x16.png"
    params = {"recipe": recipe, "review": False}
    for path in (output, repeat):
        project = path.with_suffix(".pixelcraft")
        payload = structured(
            await call_on(client, "render_sprite", {**params, "path": str(project)})
        )
        if payload is None or payload.get("recipe") != recipe:
            raise ValueError(f"{material}: render_sprite did not return the expected recipe.")
        exported = structured(
            await call_on(
                client,
                "export_png",
                {
                    "path": str(project),
                    "out_path": str(path),
                    "scale": 1,
                },
            )
        )
        if exported is None or exported.get("exported") != str(path):
            raise ValueError(f"{material}: missing true-size PNG export.")

    img = _open(output)
    expected = _open(_BASELINE / output.name)
    if img.size != _SIZE or expected.size != _SIZE:
        raise ValueError(f"{material}: recipe and reference must both be 16x16.")
    delta = changed_mask(expected, img)
    if delta.getbbox() is not None:
        # Keep the new sprite visible underneath the marked differences.
        marked = img.copy()
        marked.paste("#ff3ed1", (0, 0), delta.point([0] + [255] * 255))
        marked.save(out / f"sword_{material}_diff_16x16.png")

    payload = structured(
        await call_on(
            client,
            "inspect_canvas",
            {
                "path": str(output),
                "image": False,
                "components": True,
            },
        )
    )
    if payload is None:
        raise ValueError(f"{material}: inspect_canvas returned no measurements.")
    parts = payload["components"]
    return {
        "material": material,
        "bounds": img.getbbox(),
        "occupied_pixels": parts["pixels"],
        "components": parts["count"],
        "single_pixels": parts["single_pixels"],
        "changed_from_reference": sum(delta.histogram()[1:]),
        "deterministic": _open(repeat).tobytes() == img.tobytes(),
        "matches_geometry": img.getbbox() == _EXPECTED_BOUNDS and parts["count"] == 1,
    }


async def run(out: Path) -> dict:
    recipe = json.loads((_BASELINE / "sword.json").read_text(encoding="utf-8"))
    async with Client(mcp) as client:
        cases = [await _render_case(client, out, material, recipe) for material in _MATERIALS]
    images = [_open(out / f"sword_{material}_16x16.png") for material in _MATERIALS]
    silhouettes = {img.getchannel("A").tobytes() for img in images}
    appearances = {img.tobytes() for img in images}
    passed = (
        len(silhouettes) == 1
        and len(appearances) == len(cases)
        and all(
            case["deterministic"]
            and case["matches_geometry"]
            and not case["changed_from_reference"]
            for case in cases
        )
    )
    return {
        "passed": passed,
        "same_silhouette": len(silhouettes) == 1,
        "distinct_materials": len(appearances),
        "cases": cases,
    }


def main() -> None:
    reports = _ROOT / "reports"
    reports.mkdir(exist_ok=True)
    out = Path(mkdtemp(prefix="recipes_", dir=reports))
    summary = asyncio.run(run(out))
    report = json.dumps(summary, indent=2)
    (out / "report.json").write_text(report + "\n", encoding="utf-8")
    print(report)
    print(f"Recipe images and report: {out}")
    if not summary["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
