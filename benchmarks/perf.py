"""Performance benchmark for pixelcraft-mcp.

Measures end-to-end latency of representative tool calls, run in-process via
fastmcp.Client (one client session per run, so per-tool client creation
overhead is excluded). Run:

    uv run python -m benchmarks.perf
    uv run python benchmarks/perf.py

Results are printed as JSON and written to benchmarks/reports/perf_<timestamp>.json.
"""

from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import argparse
import asyncio
import json
import statistics
import time
from collections.abc import Awaitable, Callable
from random import Random
from typing import Any

from fastmcp import Client
from PIL import Image, ImageDraw

from benchmarks.harness import (
    TempWorkspace,
    call_on,
    call_sync,
    compare_perf_results,
    load_json,
    peak_memory_mb,
    structured,
)
from pixelcraft_mcp.server import mcp

DEFAULT_BASELINE = Path(__file__).resolve().parent / "baselines" / "perf_v0.0.4.json"


async def _run_once(client, fn: Callable[[Any], Awaitable[None]]) -> None:
    await fn(client)


def time_async_runs(
    make_run: Callable[[], Callable[[Any], Awaitable[None]]],
    n: int = 5,
) -> dict[str, float]:
    """Time an async scenario n times. make_run() returns the run_once(client) coroutine-factory."""
    times: list[float] = []
    for _ in range(n):
        run_once = make_run()
        t0 = time.perf_counter()

        async def one(run_once=run_once):
            async with Client(mcp) as client:
                await run_once(client)

        asyncio.run(one())
        times.append((time.perf_counter() - t0) * 1000.0)
    return {
        "n": n,
        "min_ms": round(min(times), 3),
        "median_ms": round(statistics.median(times), 3),
        "mean_ms": round(statistics.mean(times), 3),
        "max_ms": round(max(times), 3),
        "stdev_ms": round(statistics.stdev(times), 3) if len(times) > 1 else 0.0,
    }


def scenario_batch_20_draw_line(size: int) -> dict:
    def make_run():
        async def run_once(client):
            with TempWorkspace() as d:
                canvas = d / f"batch_{size}.png"
                await call_on(
                    client, "create_canvas", {"path": str(canvas), "width": size, "height": size}
                )
                ops = [
                    {
                        "op": "draw_line",
                        "params": {
                            "x0": i % (size - 1),
                            "y0": (i * 3) % (size - 1),
                            "x1": (i * 7) % size,
                            "y1": (i * 5) % size,
                            "color": "#c22e2e",
                        },
                    }
                    for i in range(20)
                ]
                res = await call_on(client, "batch", {"path": str(canvas), "operations": ops})
                payload = structured(res)
                assert payload is not None and payload.get("ok") == 20, payload

        return run_once

    stats = time_async_runs(make_run, n=5)

    # memory measured on one sync-equivalent run via call_sync path is skipped;
    # reuse a simple sync run for peak memory.
    def sync_run():
        with TempWorkspace() as d:
            canvas = d / f"batch_{size}.png"
            call_sync("create_canvas", {"path": str(canvas), "width": size, "height": size})
            ops = [
                {
                    "op": "draw_line",
                    "params": {
                        "x0": i % (size - 1),
                        "y0": (i * 3) % (size - 1),
                        "x1": (i * 7) % size,
                        "y1": (i * 5) % size,
                        "color": "#c22e2e",
                    },
                }
                for i in range(20)
            ]
            call_sync("batch", {"path": str(canvas), "operations": ops})

    mem = peak_memory_mb(sync_run)
    return {
        "id": f"batch_20_draw_line_{size}x{size}",
        "category": "performance",
        "metrics": {**stats, "peak_memory_mb": mem},
    }


def scenario_render_motion_bob() -> dict:
    def make_run():
        async def run_once(client):
            with TempWorkspace() as d:
                canvas = d / "sprite.png"
                rig = d / "sprite_rig.json"
                await call_on(
                    client, "create_canvas", {"path": str(canvas), "width": 16, "height": 16}
                )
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
                res = await call_on(
                    client,
                    "render_motion",
                    {
                        "rig_path": str(rig),
                        "motion": "bob",
                        "out_dir": str(d / "frames"),
                        "preview": False,
                    },
                )
                payload = structured(res)
                assert payload is not None and payload.get("frames") == 4, payload

        return run_once

    stats = time_async_runs(make_run, n=5)

    def sync_run():
        with TempWorkspace() as d:
            canvas = d / "sprite.png"
            rig = d / "sprite_rig.json"
            call_sync("create_canvas", {"path": str(canvas), "width": 16, "height": 16})
            call_sync(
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
            call_sync(
                "define_rig",
                {
                    "rig_path": str(rig),
                    "source": str(canvas),
                    "parts": [{"name": "body", "x": 5, "y": 5, "width": 6, "height": 6}],
                    "preview": False,
                },
            )
            call_sync(
                "render_motion",
                {
                    "rig_path": str(rig),
                    "motion": "bob",
                    "out_dir": str(d / "frames"),
                    "preview": False,
                },
            )

    mem = peak_memory_mb(sync_run)
    return {
        "id": "render_motion_bob_16x16",
        "category": "performance",
        "metrics": {**stats, "peak_memory_mb": mem},
    }


def scenario_export_png_8x() -> dict:
    def make_run():
        async def run_once(client):
            with TempWorkspace() as d:
                canvas = d / "sprite.png"
                await call_on(
                    client, "create_canvas", {"path": str(canvas), "width": 16, "height": 16}
                )
                await call_on(
                    client,
                    "draw_rect",
                    {
                        "path": str(canvas),
                        "x": 2,
                        "y": 2,
                        "width": 12,
                        "height": 12,
                        "color": "crimson",
                        "filled": True,
                    },
                )
                res = await call_on(client, "export_png", {"path": str(canvas), "scale": 8})
                payload = structured(res)
                assert payload is not None and payload.get("scale") == 8, payload

        return run_once

    stats = time_async_runs(make_run, n=5)

    def sync_run():
        with TempWorkspace() as d:
            canvas = d / "sprite.png"
            call_sync("create_canvas", {"path": str(canvas), "width": 16, "height": 16})
            call_sync(
                "draw_rect",
                {
                    "path": str(canvas),
                    "x": 2,
                    "y": 2,
                    "width": 12,
                    "height": 12,
                    "color": "crimson",
                    "filled": True,
                },
            )
            call_sync("export_png", {"path": str(canvas), "scale": 8})

    mem = peak_memory_mb(sync_run)
    return {
        "id": "export_png_8x_16x16",
        "category": "performance",
        "metrics": {**stats, "peak_memory_mb": mem},
    }


def scenario_finish_piece() -> dict:
    def make_run():
        async def run_once(client):
            with TempWorkspace() as d:
                canvas = d / "sprite.png"
                out = d / "finished@4x.png"
                await call_on(
                    client, "create_canvas", {"path": str(canvas), "width": 16, "height": 16}
                )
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
                res = await call_on(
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
                payload = structured(res)
                assert payload is not None and "export" in payload.get("applied", []), payload

        return run_once

    stats = time_async_runs(make_run, n=5)

    def sync_run():
        with TempWorkspace() as d:
            canvas = d / "sprite.png"
            out = d / "finished@4x.png"
            call_sync("create_canvas", {"path": str(canvas), "width": 16, "height": 16})
            call_sync(
                "paint_grid",
                {
                    "path": str(canvas),
                    "x": 2,
                    "y": 2,
                    "rows": ["XXXX", "X..X", "X..X", "XXXX"],
                    "legend": {"X": "#c22e2e"},
                },
            )
            call_sync(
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

    mem = peak_memory_mb(sync_run)
    return {
        "id": "finish_piece_16x16",
        "category": "performance",
        "metrics": {**stats, "peak_memory_mb": mem},
    }


def scenario_style_report() -> dict:
    def make_run():
        async def run_once(client):
            with TempWorkspace() as d:
                canvas = d / "sprite.png"
                await call_on(
                    client, "create_canvas", {"path": str(canvas), "width": 16, "height": 16}
                )
                await call_on(
                    client,
                    "draw_rect",
                    {
                        "path": str(canvas),
                        "x": 2,
                        "y": 2,
                        "width": 12,
                        "height": 12,
                        "color": "crimson",
                        "filled": True,
                    },
                )
                res = await call_on(client, "style_report", {"path": str(canvas)})
                payload = structured(res)
                assert payload is not None and "colors" in payload, payload

        return run_once

    stats = time_async_runs(make_run, n=5)

    def sync_run():
        with TempWorkspace() as d:
            canvas = d / "sprite.png"
            call_sync("create_canvas", {"path": str(canvas), "width": 16, "height": 16})
            call_sync(
                "draw_rect",
                {
                    "path": str(canvas),
                    "x": 2,
                    "y": 2,
                    "width": 12,
                    "height": 12,
                    "color": "crimson",
                    "filled": True,
                },
            )
            call_sync("style_report", {"path": str(canvas)})

    mem = peak_memory_mb(sync_run)
    return {
        "id": "style_report_16x16",
        "category": "performance",
        "metrics": {**stats, "peak_memory_mb": mem},
    }


def analysis_scenarios() -> list[dict]:
    """Measure pixel analysis with PNG fixtures generated outside the timed calls."""
    with TempWorkspace() as directory:
        size = 512
        tile = directory / "high_color.png"
        random_rgb = Random(21).randbytes(size * size * 3)
        Image.frombytes("RGB", (size, size), random_rgb).save(tile)
        frames = []
        for i in range(12):
            frame = Image.new("RGBA", (64, 64))
            ImageDraw.Draw(frame).rectangle((9, 8 + i, 35, 40 + i), fill="crimson")
            path = directory / f"frame_{i:02d}.png"
            frame.save(path)
            frames.append(str(path))

        workloads = [
            (
                "inspect_canvas_high_color_512x512",
                "inspect_canvas",
                {"path": str(tile), "image": False, "edge_contrast": True},
                "edge_contrast",
            ),
            (
                "compare_canvas_64x64",
                "compare_canvas",
                {"before": frames[0], "after": frames[-1]},
                "changed",
            ),
            (
                "plan_frame_alignment_12x64x64",
                "plan_frame_alignment",
                {"frame_paths": frames},
                "frames",
            ),
        ]
        return [_measure_analysis(*workload) for workload in workloads]


def _measure_analysis(scenario_id: str, tool: str, params: dict, expected: str) -> dict:
    async def run_once(client):
        payload = structured(await call_on(client, tool, params))
        assert payload is not None and payload[expected], payload

    stats = time_async_runs(lambda: run_once, n=3)
    memory = peak_memory_mb(lambda: call_sync(tool, params))
    return {
        "id": scenario_id,
        "category": "performance",
        "metrics": {**stats, "peak_memory_mb": memory},
    }


def scenario_render_motion_multi_part_rotation() -> dict:
    """Time a 24-frame articulated cycle with independent rotations and parent joints."""
    with TempWorkspace() as directory:
        canvas = directory / "rotation_atlas.png"
        rig_path = directory / "rotation_rig.json"
        atlas = Image.new("RGBA", (64, 64))
        draw = ImageDraw.Draw(atlas)
        # Draw separate source pieces, including thin outlines and transparent gaps.
        source_parts = {
            "torso": (0, 0, 16, 20, "#577b87"),
            "head": (20, 0, 12, 12, "#d8a56a"),
            "upper_arm": (36, 0, 6, 14, "#a84f4f"),
            "forearm": (44, 0, 5, 12, "#d8a56a"),
            "thigh": (0, 26, 7, 16, "#4a527a"),
            "shin": (10, 26, 6, 13, "#627192"),
        }
        for x, y, w, h, color in source_parts.values():
            draw.rounded_rectangle((x, y, x + w - 1, y + h - 1), radius=2, fill=color)
            draw.line((x + 1, y + 2, x + 1, y + h - 3), fill="#242838")
        atlas.save(canvas)

        def part(name, source, **placement):
            x, y, width, height, _ = source_parts[source]
            return {"name": name, "x": x, "y": y, "width": width, "height": height, **placement}

        parts = [
            part("torso", "torso", at_x=30, at_y=24, pivot_x=8, pivot_y=10),
            part("head", "head", parent="torso", at_x=32, at_y=12, pivot_x=6, pivot_y=11),
            part("arm_front", "upper_arm", parent="torso", at_x=24, at_y=25),
            part("forearm_front", "forearm", parent="arm_front"),
            part("arm_back", "upper_arm", parent="torso", at_x=46, at_y=25),
            part("forearm_back", "forearm", parent="arm_back"),
            part("leg_front", "thigh", parent="torso", at_x=30, at_y=42),
            part("shin_front", "shin", parent="leg_front"),
            part("leg_back", "thigh", parent="torso", at_x=39, at_y=42),
            part("shin_back", "shin", parent="leg_back"),
        ]
        defined = call_sync(
            "define_rig",
            {
                "source": str(canvas),
                "rig_path": str(rig_path),
                "parts": parts,
                "frame_width": 80,
                "frame_height": 80,
                "preview": False,
            },
        )
        assert not defined.is_error, defined.content

        def angle(amplitude):
            return {"angle": [[0, 0], [0.25, amplitude], [0.5, 0], [0.75, -amplitude]]}

        params = {
            "rig_path": str(rig_path),
            "out_dir": str(directory / "frames"),
            "frames": 24,
            "custom": {
                "torso": angle(9),
                "head": angle(-12),
                "arm_front": angle(35),
                "forearm_front": angle(48),
                "arm_back": angle(-35),
                "forearm_back": angle(-48),
                "leg_front": angle(-30),
                "shin_front": angle(40),
                "leg_back": angle(30),
                "shin_back": angle(-40),
            },
            "ground_lock": False,
            "preview": False,
            "overwrite": True,
        }

        def check(result):
            payload = structured(result)
            assert not result.is_error and payload is not None, result.content
            assert payload["frames"] == 24 and len(payload["frame_paths"]) == 24, payload
            assert payload["frame_size"] == "80x80", payload
            assert any(item["changed_pixels"] for item in payload["loop"]["transitions"]), payload

        async def run_once(client):
            check(await call_on(client, "render_motion", params))

        # Fixture construction and rig setup are intentionally outside the timing.
        stats = time_async_runs(lambda: run_once, n=5)
        memory = peak_memory_mb(lambda: check(call_sync("render_motion", params)))
        return {
            "id": "render_motion_rotation_10_parts_24_frames_80x80",
            "category": "performance",
            "metrics": {**stats, "peak_memory_mb": memory},
        }


def run_all(*, include_analysis: bool = False, include_rotation: bool = False) -> dict:
    scenarios = [
        scenario_batch_20_draw_line(64),
        scenario_batch_20_draw_line(256),
        scenario_render_motion_bob(),
        scenario_export_png_8x(),
        scenario_finish_piece(),
        scenario_style_report(),
    ]
    if include_analysis:
        scenarios.extend(analysis_scenarios())
    if include_rotation:
        scenarios.append(scenario_render_motion_multi_part_rotation())
    return {
        "suite": "perf",
        "version": "0.0.4",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "scenarios": scenarios,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Performance benchmark for pixelcraft-mcp")
    parser.add_argument(
        "--baseline", type=Path, default=DEFAULT_BASELINE, help="Baseline JSON to compare against"
    )
    parser.add_argument(
        "--tolerance", type=float, default=20.0, help="Regression tolerance in percent"
    )
    parser.add_argument("--no-baseline", action="store_true", help="Skip baseline comparison")
    parser.add_argument(
        "--include-analysis", action="store_true", help="Include the three pixel-analysis workloads"
    )
    parser.add_argument(
        "--include-rotation", action="store_true", help="Include the multi-part rotation workload"
    )
    args = parser.parse_args(argv)

    result = run_all(include_analysis=args.include_analysis, include_rotation=args.include_rotation)

    comparison = None
    if not args.no_baseline and args.baseline.exists():
        baseline = load_json(args.baseline)
        comparison = compare_perf_results(result, baseline, args.tolerance)
        result["baseline_comparison"] = comparison
        print("\nBaseline comparison:")
        print(json.dumps(comparison, indent=2))
    elif not args.no_baseline:
        print(f"\nBaseline not found: {args.baseline}")

    text = json.dumps(result, indent=2)
    print(text)

    out_dir = Path(__file__).resolve().parent / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"perf_{time.strftime('%Y%m%d_%H%M%S')}.json"
    out_path.write_text(text, encoding="utf-8")
    print(f"\nWrote {out_path}")

    if comparison is not None and not comparison["passed"]:
        print(f"\nPerformance regression detected: {comparison['regressions']}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
