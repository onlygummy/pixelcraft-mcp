# Benchmarks

Server-side benchmarks for pixelcraft-mcp. They drive the MCP tools through an
in-process FastMCP client, so no AI model is required.

## What is covered

- Performance: latency and peak memory for six representative tool-call scenarios.
- Quality and regression: eleven golden-path scenarios whose lint, style_report,
  and check_loop metrics are checked against per-scenario thresholds.
- Agent capability: deferred until an AI model is available.

Runs are manual or nightly and are not CI-gated.

## Run

Prerequisites: `uv sync`.

```sh
uv sync
uv run python -m benchmarks.perf
uv run python -m benchmarks.quality
```

Compare against a baseline (default baselines are used automatically when
present):

```sh
uv run python -m benchmarks.perf --baseline benchmarks/baselines/perf_v0.0.4.json --tolerance 20
uv run python -m benchmarks.quality --baseline benchmarks/baselines/quality_v0.0.4.json --tolerance 10
```

- `--no-baseline` skips comparison.
- Perf defaults to 20% tolerance; quality defaults to 10% tolerance.
- Comparison prints delta and exits nonzero on regression.

The equivalent script form also works: `uv run python benchmarks/perf.py` and
`uv run python benchmarks/quality.py`.

Each run writes a timestamped JSON report under `benchmarks/reports/`
(`perf_<timestamp>.json` or `quality_<timestamp>.json`). That directory is
gitignored; reports are generated artifacts.

Lint and type check the benchmark code:

```sh
uv run ruff check benchmarks
uv run ty check
```

## Files

| File | Purpose |
| --- | --- |
| `benchmarks/harness.py` | In-process FastMCP client helpers, timing, memory, TempWorkspace |
| `benchmarks/perf.py` | Six performance scenarios; writes the perf report |
| `benchmarks/scenarios.py` | Eleven golden-path scenarios and their thresholds |
| `benchmarks/quality.py` | Runs scenarios, collects metrics, checks thresholds; writes the quality report |
| `benchmarks/baselines/perf_v0.0.4.json` | Committed v0.0.4 performance baseline |
| `benchmarks/baselines/quality_v0.0.4.json` | Committed v0.0.4 quality baseline |

## Thresholds

- Automated metrics only: lint score, color count, stray pixels, outline
  coverage, and loop seam verdict.
- Thresholds are per-scenario and stored in `benchmarks/scenarios.py`.
- No pixel or golden PNG comparison; regression catches metric drift only.
- Performance reports use the median of five runs. Quality thresholds come from
  the v0.0.4 baseline pass.
- When tool behavior changes, review thresholds alongside the PR. Update
  baselines only on intentional improvements.

## Windows PowerShell

On Windows PowerShell, unittest writes progress dots to stderr, which can make a
run report a nonzero exit code even when it succeeds. The benchmark scripts
print their own status instead: quality prints per-scenario PASS or FAIL plus a
pass rate, and perf prints JSON plus a `Wrote ...` line. Judge success from that
output rather than from the exit code.
" path">
D:\Users\cp6910120\Repository\space\mcp\pixelcraft-mcp\benchmarks\README.md
