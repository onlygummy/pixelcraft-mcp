"""Quality / regression benchmark for pixelcraft-mcp.

Runs hand-authored golden-path scenarios, collects lint / style_report /
check_loop metrics, and compares them against per-scenario thresholds.
No AI model required. Run:

    uv run python -m benchmarks.quality
    uv run python benchmarks/quality.py
"""

from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import argparse
import asyncio
import json
import time
from typing import Any

from fastmcp import Client

from benchmarks.harness import (
    TempWorkspace,
    call_on,
    compare_quality_results,
    load_json,
    structured,
)
from benchmarks.scenarios import Scenario, build_scenarios, set_current_scenario
from pixelcraft_mcp.server import mcp

DEFAULT_BASELINE = Path(__file__).resolve().parent / "baselines" / "quality_v0.0.4.json"


async def collect_metrics(client, canvas: Path, frame_paths: list[str]) -> dict[str, Any]:
    metrics: dict[str, Any] = {}

    lint_res = await call_on(client, "lint", {"path": str(canvas), "max_colors": 16, "fix": False})
    lint = structured(lint_res) or {}
    metrics["lint_score"] = lint.get("score")
    metrics["lint_colors"] = lint.get("colors")
    metrics["lint_strays"] = lint.get("strays")
    metrics["lint_near_duplicates"] = lint.get("near_duplicates")
    metrics["lint_outline_coverage"] = lint.get("outline_coverage")
    metrics["colors"] = metrics["lint_colors"]  # primary color metric
    metrics["strays"] = metrics["lint_strays"]
    metrics["outline_coverage"] = metrics["lint_outline_coverage"]

    style_res = await call_on(client, "style_report", {"path": str(canvas), "max_colors": 16})
    style = structured(style_res) or {}
    metrics["style_colors"] = style.get("colors")
    metrics["style_budget"] = style.get("budget")
    metrics["style_over_budget"] = style.get("over_budget")
    metrics["style_near_duplicate_pairs"] = style.get("near_duplicate_pairs")
    metrics["style_pure_colors"] = style.get("pure_colors")
    metrics["style_dither_percent"] = style.get("dither_percent")
    outline = style.get("outline") or {}
    metrics["style_outline_coverage"] = outline.get("coverage")
    silhouette = style.get("silhouette") or {}
    metrics["style_symmetry_percent"] = silhouette.get("symmetry_percent")

    if frame_paths:
        cl_res = await call_on(client, "check_loop", {"frame_paths": frame_paths})
        cl = structured(cl_res) or {}
        loop = cl.get("loop") or {}
        seam = loop.get("seam") or {}
        metrics["loop_seam"] = seam.get("verdict")
        metrics["loop_changed_pixels_mean"] = None
        trans = loop.get("transitions") or []
        if trans:
            cps = [t.get("changed_pixels", 0) for t in trans]
            metrics["loop_changed_pixels_mean"] = round(sum(cps) / len(cps), 2)

    return metrics


def check_thresholds(metrics: dict[str, Any], thresholds: dict[str, Any]) -> list[str]:
    failures: list[str] = []
    for key, expected in thresholds.items():
        if key.endswith("_min"):
            metric = key[:-4]
            actual = metrics.get(metric)
            if actual is None or actual < expected:
                failures.append(f"{metric}: {actual} < {expected}")
        elif key.endswith("_max"):
            metric = key[:-4]
            actual = metrics.get(metric)
            if actual is None or actual > expected:
                failures.append(f"{metric}: {actual} > {expected}")
        elif key.endswith("_eq"):
            metric = key[:-3]
            actual = metrics.get(metric)
            if actual != expected:
                failures.append(f"{metric}: {actual} != {expected}")
        else:
            # direct equality
            actual = metrics.get(key)
            if actual != expected:
                failures.append(f"{key}: {actual} != {expected}")
    return failures


async def run_scenario(scenario: Scenario) -> dict[str, Any]:
    set_current_scenario(scenario)
    scenario.frame_paths = []
    with TempWorkspace() as d:
        async with Client(mcp) as client:
            canvas = await scenario.run(client, d)  # type: ignore[misc]
            metrics = await collect_metrics(client, canvas, scenario.frame_paths)
    failures = check_thresholds(metrics, scenario.thresholds)
    return {
        "id": scenario.id,
        "category": scenario.category,
        "description": scenario.description,
        "passed": len(failures) == 0,
        "failures": failures,
        "metrics": metrics,
        "thresholds": scenario.thresholds,
    }


def run_all() -> dict:
    scenarios = build_scenarios()
    results = []
    for s in scenarios:
        try:
            r = asyncio.run(run_scenario(s))
        except Exception as exc:  # noqa: BLE001
            r = {
                "id": s.id,
                "category": s.category,
                "description": s.description,
                "passed": False,
                "failures": [f"ERROR: {exc}"],
                "metrics": {},
                "thresholds": s.thresholds,
            }
        results.append(r)
        status = "PASS" if r["passed"] else "FAIL"
        print(f"[{status}] {r['id']}  {r.get('failures', [])}")

    passed = sum(1 for r in results if r["passed"])
    return {
        "suite": "quality",
        "version": "0.0.4",
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "total": len(results),
        "passed": passed,
        "failed": len(results) - passed,
        "pass_rate": round(passed / len(results), 3) if results else 0.0,
        "scenarios": results,
    }


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="Quality benchmark for pixelcraft-mcp")
    parser.add_argument(
        "--baseline", type=Path, default=DEFAULT_BASELINE, help="Baseline JSON to compare against"
    )
    parser.add_argument(
        "--tolerance", type=float, default=10.0, help="Regression tolerance in percent"
    )
    parser.add_argument("--no-baseline", action="store_true", help="Skip baseline comparison")
    args = parser.parse_args(argv)

    result = run_all()

    comparison = None
    if not args.no_baseline and args.baseline.exists():
        baseline = load_json(args.baseline)
        comparison = compare_quality_results(result, baseline, args.tolerance)
        result["baseline_comparison"] = comparison
        print("\nBaseline comparison:")
        print(json.dumps(comparison, indent=2))
    elif not args.no_baseline:
        print(f"\nBaseline not found: {args.baseline}")

    text = json.dumps(result, indent=2)
    out_dir = Path(__file__).resolve().parent / "reports"
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"quality_{time.strftime('%Y%m%d_%H%M%S')}.json"
    out_path.write_text(text, encoding="utf-8")
    print(f"\nWrote {out_path}")
    print(f"Pass rate: {result['passed']}/{result['total']}")

    if comparison is not None and not comparison["passed"]:
        print(f"\nQuality regression detected: {comparison['regressions']}")
        raise SystemExit(1)


if __name__ == "__main__":
    main()
