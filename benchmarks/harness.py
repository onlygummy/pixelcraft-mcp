"""Shared harness for pixelcraft-mcp benchmarks.

Provides in-process MCP invocation (via fastmcp.Client, same as the test
suite) and timing helpers. Keeping invocation in-process isolates server
behavior from client/transport overhead; transport-level latency is measured
separately when needed.
"""

from __future__ import annotations

import asyncio
import json
import statistics
import tempfile
import time
import tracemalloc
from collections.abc import Callable
from pathlib import Path
from typing import Any

from fastmcp import Client

from pixelcraft_mcp.server import mcp


def run(coro):
    """Run an async coroutine synchronously."""
    return asyncio.run(coro)


async def call(name: str, params: dict[str, Any]):
    """Invoke a tool in-process and return the CallToolResult (new client)."""
    async with Client(mcp) as client:
        return await client.call_tool(name, {"params": params})


async def call_on(client, name: str, params: dict[str, Any]):
    """Invoke a tool on an already-open client (avoids per-call client overhead)."""
    return await client.call_tool(name, {"params": params})


def call_sync(name: str, params: dict[str, Any]):
    return run(call(name, params))


def structured(result) -> dict[str, Any] | None:
    """Extract structured_content as a dict (or None on error)."""
    sc = getattr(result, "structured_content", None)
    if sc is None:
        # Fall back to parsing text content.
        for item in getattr(result, "content", []) or []:
            text = getattr(item, "text", None)
            if text:
                try:
                    return json.loads(text)
                except (json.JSONDecodeError, ValueError):
                    continue
    return sc


def is_error(result) -> bool:
    return bool(getattr(result, "is_error", False))


def time_runs(fn: Callable[[], Any], n: int = 5) -> dict[str, float]:
    """Run `fn` n times and return timing stats in milliseconds."""
    times: list[float] = []
    for _ in range(n):
        t0 = time.perf_counter()
        fn()
        times.append((time.perf_counter() - t0) * 1000.0)
    return {
        "n": n,
        "min_ms": round(min(times), 3),
        "median_ms": round(statistics.median(times), 3),
        "mean_ms": round(statistics.mean(times), 3),
        "max_ms": round(max(times), 3),
        "stdev_ms": round(statistics.stdev(times), 3) if len(times) > 1 else 0.0,
    }


def peak_memory_mb(fn: Callable[[], Any]) -> float:
    """Peak RSS-ish memory (tracemalloc) for one run, in MB."""
    tracemalloc.start()
    try:
        fn()
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    return round(peak / (1024 * 1024), 3)


class TempWorkspace:
    """Context manager providing a fresh temp directory."""

    def __init__(self):
        self._tmp = None
        self.path: Path | None = None

    def __enter__(self) -> Path:
        self._tmp = tempfile.TemporaryDirectory()
        self.path = Path(self._tmp.name)
        return self.path

    def __exit__(self, *exc):
        if self._tmp is not None:
            self._tmp.cleanup()
            self._tmp = None
            self.path = None
        return False


# ---------------------------------------------------------------------------
# Baseline comparison
# ---------------------------------------------------------------------------


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


QUALITY_COMPARE_METRICS: dict[str, str] = {
    "lint_score": "higher",
    "colors": "lower",
    "strays": "lower",
    "outline_coverage": "higher",
    "loop_seam": "equal",
}

PERF_COMPARE_METRICS: tuple[str, ...] = ("median_ms", "peak_memory_mb")


def _delta_percent(current: float | int | None, baseline: float | int | None) -> float | None:
    if current is None or baseline in (None, 0):
        return None
    return round((current - baseline) / baseline * 100.0, 2)


def compare_perf_results(
    current: dict[str, Any],
    baseline: dict[str, Any],
    tolerance_percent: float,
) -> dict[str, Any]:
    by_id = {s["id"]: s for s in baseline.get("scenarios", [])}
    comparisons: list[dict[str, Any]] = []
    regressions: list[str] = []
    missing: list[str] = []

    for scenario in current.get("scenarios", []):
        sid = scenario["id"]
        base_scenario = by_id.get(sid)
        if base_scenario is None:
            missing.append(sid)
            continue
        cur_metrics = scenario.get("metrics", {})
        base_metrics = base_scenario.get("metrics", {})
        metric_results: dict[str, Any] = {}
        for metric in PERF_COMPARE_METRICS:
            cur = cur_metrics.get(metric)
            base = base_metrics.get(metric)
            regressed = False
            if cur is not None and base is not None:
                limit = base * (1.0 + tolerance_percent / 100.0)
                regressed = cur > limit
            if regressed:
                regressions.append(f"{sid}.{metric}: {cur} > {base} (+{tolerance_percent}%)")
            metric_results[metric] = {
                "baseline": base,
                "current": cur,
                "delta": None if cur is None or base is None else round(cur - base, 3),
                "delta_percent": _delta_percent(cur, base),
                "regressed": regressed,
            }
        comparisons.append({"id": sid, "metrics": metric_results})

    return {
        "baseline_version": baseline.get("version"),
        "tolerance_percent": tolerance_percent,
        "regressions": regressions,
        "missing_in_baseline": missing,
        "comparisons": comparisons,
        "passed": len(regressions) == 0 and len(missing) == 0,
    }


def compare_quality_results(
    current: dict[str, Any],
    baseline: dict[str, Any],
    tolerance_percent: float,
) -> dict[str, Any]:
    by_id = {s["id"]: s for s in baseline.get("scenarios", [])}
    comparisons: list[dict[str, Any]] = []
    regressions: list[str] = []
    missing: list[str] = []

    for scenario in current.get("scenarios", []):
        sid = scenario["id"]
        base_scenario = by_id.get(sid)
        if base_scenario is None:
            missing.append(sid)
            continue
        cur_metrics = scenario.get("metrics", {})
        base_metrics = base_scenario.get("metrics", {})
        metric_results: dict[str, Any] = {}
        for metric, direction in QUALITY_COMPARE_METRICS.items():
            cur = cur_metrics.get(metric)
            base = base_metrics.get(metric)
            if cur is None or base is None:
                continue
            regressed = False
            if direction == "higher":
                regressed = cur < base * (1.0 - tolerance_percent / 100.0)
            elif direction == "lower":
                regressed = cur > base * (1.0 + tolerance_percent / 100.0)
            elif direction == "equal":
                regressed = cur != base
            if regressed:
                regressions.append(f"{sid}.{metric}: {cur} vs baseline {base}")
            metric_results[metric] = {
                "baseline": base,
                "current": cur,
                "delta": round(cur - base, 3)
                if isinstance(cur, (int, float)) and isinstance(base, (int, float))
                else None,
                "delta_percent": _delta_percent(cur, base)
                if isinstance(cur, (int, float)) and isinstance(base, (int, float))
                else None,
                "regressed": regressed,
            }
        comparisons.append({"id": sid, "metrics": metric_results})

    return {
        "baseline_version": baseline.get("version"),
        "tolerance_percent": tolerance_percent,
        "regressions": regressions,
        "missing_in_baseline": missing,
        "comparisons": comparisons,
        "passed": len(regressions) == 0 and len(missing) == 0,
    }
