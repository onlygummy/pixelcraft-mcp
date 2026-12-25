# AGENTS.md

## Project

- `pixelcraft-mcp` 0.0.2 is a local MCP server (FastMCP 4, Pillow, pydantic) that gives an AI model tools to create pixel art on plain PNG files.
- Python >=3.11. Use uv with the `uv_build` backend; `uv.lock` is committed. Source lives under `src/pixelcraft_mcp/`.
- The repo has `README.md`, `docs/` (4 user pages), `examples/` (sample canvas `test_gem_16x16.png` and its 8x export `test_gem@8x.png`), `src/`, `tests/`, `.github/` (CI workflow, publish workflow, and dependabot config), `LICENSE` (MIT), `pyproject.toml`, `.gitignore`, and `AGENTS.md`.
- `.github/workflows/ci.yml` runs the tests and `uv build` on ubuntu-latest and windows-latest with Python 3.11 and 3.14. `.github/workflows/publish.yml` runs on pushed version tags in two jobs: `build` checks `v$(uv version --short)` equals the tag, runs `uv build`, and uploads `dist/`; `publish` runs in environment `pypi` with `id-token: write`, runs `uv publish` via PyPI Trusted Publishing, and creates the GitHub release. `.github/dependabot.yml` covers the `uv` and `github-actions` ecosystems weekly. `.github/workflows/ci.yml` also has a `lint` job (ubuntu-latest, Python 3.14) running `uv sync --locked`, `uv run ruff check`, `uv run ruff format --check`, and `uv run ty check`; dev tooling is the PEP 735 `dev` dependency group (`ruff>=0.17.8,<1.0.0`, `ty>=1.5.0,<2.0.0`) with `[tool.ruff]` (py311, line length 100, explicit `select`, per-file-ignores for `server.py` F401 and `rig.py` TRY004) and `[tool.ty.environment] python-version = "3.11"`; targeted `# noqa: BLE001` marks the three intentional catch-all sites that implement the error contract; `ruff format` also checks Python code blocks in Markdown docs.
- The package ships `py.typed` (PEP 561 marker) and is MIT licensed (`LICENSE` at the root).
- The repo-local `opencode.json` is gitignored (local only) and registers the `pixelcraft` local MCP server with OpenCode via `uv run pixelcraft-mcp`.
- File and directory names follow one convention, with no spaces in any extension (use `_` instead, for example `my_hero_32x32.png`, `sprite_rig.json`, `walk_cycle.gif`). A pixel art master (the true-size canvas) is named `<name>_<width>x<height>.<ext>`, for example `test_gem_16x16.png`. A scaled export is named `<name>@<n>x.<ext>`, where `n` is the upscale factor matching the `scale` or `export_scale` parameter, for example `test_gem@8x.png`. `@` is reserved for scale factors, so master names never use it. The tools enforce the no-whitespace rule (see `files.check_name` and `files.check_output_path` below) and teach it to the model in `INSTRUCTIONS` and `guide(topic='workflow')` Stage 0: file and folder names never contain spaces, masters are `<name>_<width>x<height>.png`, and exports are `<name>@<scale>x.png`. Tools also accept a friendly base `name` (`export_name` on `finish_piece`) and build a compliant filename from it, for example `name='my hero'` at 32x32 gives `my_hero_32x32.png`; export tools derive the name from the source canvas or first frame when no path and no name are given.

## Commands

- Use `uv run`; a bare `python` has none of the dependencies installed.
- Sync dependencies: `uv sync` (also installs the `dev` dependency group: ruff and ty).
- Lint: `uv run ruff check` (add `--fix` to apply fixes).
- Format: `uv run ruff format` (or `uv run ruff format --check` to verify without writing). `ruff format --check` also covers the Python code blocks in the Markdown docs.
- Type check: `uv run ty check`.
- Run all tests: `uv run python -m unittest discover -s tests`. Use unittest, not pytest. The 78 tests need no network or running server; `tests/test_server.py` drives the FastMCP app in memory through `fastmcp.Client`.
- Run one test file: `uv run python tests/test_server.py` (each test file has a `unittest.main()` guard), or `uv run python -m unittest discover -s tests -p test_rig.py`.
- Run the server over stdio: `uv run pixelcraft-mcp` or `uv run -m pixelcraft_mcp`. It blocks waiting for a client, so starting it to "check for errors" looks like a hang.
- Build: `uv build` writes the sdist and wheel to `dist/`. `uv publish` uploads to PyPI.
- Windows PowerShell quirk: unittest writes progress dots to stderr, so PowerShell can wrap the run in a `NativeCommandError` and report a nonzero exit code even when the run ends with `OK`. Read the `OK` line instead of the exit code.

## Architecture

- `src/pixelcraft_mcp/app.py` owns `mcp = FastMCP("pixelcraft_mcp", version=package_version(), instructions=INSTRUCTIONS, description=..., website_url=..., providers=[SkillCatalogProvider([build_skill()])])`, the `tool()` decorator, and `BATCH_OPS`. `INSTRUCTIONS` points clients at `guide(topic='workflow')`, `batch`, previews, color formats, the no-whitespace file naming rule and its `name=` shortcut, and the `Error: ` failure text.
- Each of the 42 tools is an async function in `tools/{canvas,inspection,export,frames,craft,rig,batch,reference}.py`, decorated as `@tool("name", InputModel, title=..., result=<ResultModel>, read_only=/destructive=/idempotent=/batch=/tags=)` and taking one pydantic params model. Tool bodies are annotated `-> ToolResult` and return the envelope from `preview.result`, `preview.text_result`, or `preview.image_result`; `result` is the pydantic model FastMCP turns into the outputSchema. `guide` and `ascii_view` are prose-only: they return `str` and pass no `result`.
- Every pydantic model lives in the `schemas/` package: one module per tool module plus `base.py` for the shared bases (`ResultModel` (`extra="forbid"`), `CanvasResult` (`canvas`), `PreviewCanvasResult` (optional `preview` label), `CanvasOp`, `PixelPoint`, `Point2D`), and `__init__.py` re-exports every name so tools still import from `pixelcraft_mcp.schemas`. Input models and result models (39 data-returning tools). `DrawCurveResult` exposes the JSON key `from` through an alias and `__get_pydantic_json_schema__`. `tests/test_schemas.py` guards that every model is defined once and re-exported.
- Error contract: tool bodies raise `ValueError` or `FileNotFoundError`. `tool()` catches exceptions and returns `preview.error_result(exc)`, a `ToolResult` with the `"Error: ..."` text built by `preview.error_text` and `is_error=True`. Never return error strings from a tool body and never sniff `startswith("Error")`.
- For `batch=True` tools, `BATCH_OPS` stores the undecorated implementation; `batch` calls those directly, catches exceptions itself, and reports failures in `failed`.
- Every tool publishes an MCP outputSchema (42 of 42). Data tools pass `result=<ResultModel>` to `@tool`, so `structured_content` matches the schema while the JSON text stays for models. The prose-only `guide` and `ascii_view` stay `-> str` and get FastMCP's wrapped `{"result": ...}` schema.
- Tags are server-side metadata for grouping, visibility, and discovery, not part of the MCP wire tool object. The vocabulary is `craft`, `drawing`, `canvas`, `animation`, `inspection`, `export`, `reference`.
- Keep `import pixelcraft_mcp` light: `__init__.py` exports only `__version__` and does not import fastmcp or the server. `version.package_version()` reads the installed metadata for `pixelcraft-mcp` and returns `None` when the tree is not installed.
- Pure pixel logic lives in `core/*` (color, shading, gradient, curves, spaa, lint, grid, motion, metrics). Static data lives in `data/*` (palettes, the `guide` text). Animation rig code is in `rig.py`. Loop quality metrics live in `core/motion.py` (`check_loop` and the `loop` field of `render_motion`); style metrics live in `core/metrics.py` (`style_report`).
- `skills.py` builds one Agent Skill named `pixel-art` from `GUIDES` and `PALETTES`: `GUIDES["workflow"]` as instructions, `<topic>.md` for the other guide topics, and `palettes.md`. It is registered through `SkillCatalogProvider` and published as `skill://pixel-art/SKILL.md` plus topic files. The `guide` and `palettes` tools stay the universal tool interface and read the same dicts.
- `files.load_canvas` returns `(path, image, before-copy)`. `files.resolve_canvas` and `files.resolve_rig` call `check_name` for an existing file and `check_output_path` for an output path: `check_name` rejects whitespace in the leaf name, and `check_output_path` also rejects whitespace in every missing parent directory the call would create. Existing ancestor directories outside the tool's control are left alone. A rejected name raises `ValueError` with `Name '<name>' contains whitespace. Use '_' instead of spaces in file and directory names, for example 'test_gem_16x16.png'.` `files.named_output` turns a friendly `name` into a compliant path: whitespace in every component becomes `_`, a matching extension is stripped, and `tag` goes before `ext` (`_32x32` gives `<name>_32x32.png`, `@8x` gives `<name>@8x.png`, `_sheet` gives `<name>_sheet.png`); a name without a folder lands next to `source` (or `default_dir`), and without `name` the source stem is reused with any `_<w>x<h>` master suffix removed. `files.resolve_output` takes at most one of `out_path` and `name` (both is an error): an explicit `out_path` keeps the strict no-whitespace check, and the result still passes `check_output_path`. `create_canvas`, `export_png`, `export_gif`, `export_spritesheet`, and `finish_piece` (as `export_name`) use it for their optional `name` input. `preview.py` builds the `ToolResult` envelope (`text_result`, `image_result`, `result`, `error_result`), previews, diffs, and filmstrips. `imageops.py` holds the typed pixel accessors `Pixels`/`MaskPixels` with `load_pixels`, `load_mask_pixels`, and `color_counts`, which wrap Pillow's optional/union-typed `load()` and `getpixel`; core and tool modules use them instead of `img.load()`. `files.canvas_pixels` returns flat pixels (RGBA tuples for canvases, ints for L/1 masks). `data/palettes.PALETTES` is `dict[str, Palette]` with a `Palette` TypedDict, and schema enums subclass `StrEnum`. `constants.py` is a small helper.
- `server.py` is a thin entry module: it imports `mcp` from `pixelcraft_mcp.app` and imports every `pixelcraft_mcp.tools.*` module so all 42 tools register. It exposes only `mcp`, and `__main__.py` and `tests/test_server.py` import `pixelcraft_mcp.server.mcp`.
- There is no `craft.py` facade. Import the pure logic from `pixelcraft_mcp.core.*` (color, curves, gradient, grid, lint, metrics, motion, shading, spaa) and the static content from `pixelcraft_mcp.data.*` (palettes, guides). `rig.py` stays the animation rig module (`from pixelcraft_mcp import rig`).
- The tool surface is a test contract: `tests/test_server.py` pins `EXPECTED_TOOL_COUNT = 42` and `EXPECTED_OUTPUT_SCHEMA_TOOLS = 42`, and asserts every tool has a description and a `params` input property, plus `CAPABILITY_TAGS`. Update those constants when the tool set, tags, or a `result=` model changes.
- Tool descriptions carry craft guidance on purpose (see `docs/design.md`); do not shorten them. `docs/tools.md` lists all 42 tools and must change with any tool change.
- Every mutating tool's result carries a compact `review` object (lint score, colors, issues, ready-to-run `suggest` ops) computed once in `preview.result()` by `review.py`; `CanvasOp.review` and `BatchInput.review` let callers opt out, and `lint` passes `review=False` because its payload already is the report.
- `exporting.py` holds the shared GIF and spritesheet writers used by `export_gif`, `export_spritesheet`, and `render_motion`'s inline `export` option.
- Tool names have no server-name prefix because OpenCode and MCP clients already namespace them (for example `pixelcraft.batch` in Code Mode, `mcp__pixelcraft__batch` in Claude Code); `batch` operation names equal the tool names.
- User docs live in `docs/`: `tools.md`, `animation.md`, `design.md`, `developing.md`. `README.md` is the usage entry point. Decision records in `docs/adr/` stay local (see the Docs in git table).

## Docs in git

For this project, the user decides whether development docs are committed.
Read the table before staging docs. Update an entry only from an explicit user
choice.

Decision values:
- `commit`: stage the path with the delivery.
- `local`: leave the path unstaged.

A file entry overrides a directory prefix.

| Path | Decision |
| --- | --- |
| docs/tools.md | commit |
| docs/animation.md | commit |
| docs/design.md | commit |
| docs/developing.md | commit |
| docs/adr/ | local |
