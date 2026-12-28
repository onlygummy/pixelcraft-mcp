# Benchmarks

Server-side benchmarks for pixelcraft-mcp. They drive the MCP tools through an
in-process FastMCP client, so no AI model is required.

## What is covered

- Performance: latency and peak memory for six standard and four optional tool-call scenarios.
- Quality and regression: eleven golden-path scenarios whose lint, style_report,
  and check_loop metrics are checked against per-scenario thresholds.
- Agent capability: deferred until an AI model is available.

Runs are manual or nightly and are not CI-gated.


Run `uv run python -m benchmarks.perf --include-analysis --no-baseline` to
include the three pixel-analysis workloads. The bundled baseline predates
these workloads. The new scenarios measure a 512x512 high-color edge inspection,
a before/after comparison at 64x64, and alignment of 12 frames at 64x64.
PNG generation is outside the measurement. The memory column measures Python
allocations with tracemalloc; it is not the process peak RSS.


## Multi-part rotation benchmark

Run `uv run python -m benchmarks.perf --include-rotation --no-baseline` to add
an articulated 10-part rig with parent joints and independent positive/negative
rotation channels. It renders a 24-frame, 80x80 loop through `render_motion`.
The atlas and `define_rig` setup are outside the timed calls. This scenario
measures end-to-end rendering and frame writes, reporting median latency over
five runs and peak Python allocations (tracemalloc, not total process RSS).
The v0.0.4 baseline predates this workload.

## Recipe image regression

Run `uv run python -m benchmarks.recipes` to render a 16x16 sword in wood,
iron, and gold through MCP. The checked-in PNGs in
[`baselines/sprite_recipes_v1`](baselines/sprite_recipes_v1) are version 1
pixel references. The runner checks exact pixels, repeats each render for
determinism, checks the silhouette and one-pixel margin, and verifies that the
three materials give distinct images with the same silhouette. It writes the
new sprites, a JSON report, and magenta difference images for any changed
pixels under `benchmarks/reports/`.

Review visual changes at true size and with nearest-neighbor enlargement
before updating a reference. A deliberate change to version 1 rendering
should be considered against the recipe's reproducibility contract.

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
| `benchmarks/perf.py` | Six standard and four optional performance scenarios; writes the perf report |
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
