# AGENTS.md

## Project

- `pixelcraft-mcp` 0.0.1 is a local MCP server (FastMCP 4, Pillow, pydantic) that gives an AI model tools to create pixel art on plain PNG files.
- Python >=3.11. Use uv with the `uv_build` backend; `uv.lock` is committed. Source lives under `src/pixelcraft_mcp/`.
- The repo has `README.md`, `docs/` (4 user pages), `examples/` (sample art `ranger.png`, `ranger@8x.png`), `src/`, `tests/`, `.github/` (CI workflow, publish workflow, and dependabot config), `LICENSE` (MIT), `pyproject.toml`, `.gitignore`, and `AGENTS.md`.
- `.github/workflows/ci.yml` runs the tests and `uv build` on ubuntu-latest and windows-latest with Python 3.11 and 3.14. `.github/workflows/publish.yml` runs on pushed version tags in two jobs: `build` checks `v$(uv version --short)` equals the tag, runs `uv build`, and uploads `dist/`; `publish` runs in environment `pypi` with `id-token: write`, runs `uv publish` via PyPI Trusted Publishing, and creates the GitHub release. `.github/dependabot.yml` covers the `uv` and `github-actions` ecosystems weekly. There is still no configured linter, formatter, or typechecker, and no dev dependency group.
- The package ships `py.typed` (PEP 561 marker) and is MIT licensed (`LICENSE` at the root).
- The repo-local `opencode.json` is gitignored (local only) and registers the `pixelcraft` local MCP server with OpenCode via `uv run pixelcraft-mcp`.

## Commands

- Use `uv run`; a bare `python` has none of the dependencies installed.
- Sync dependencies: `uv sync`.
- Run all tests: `uv run python -m unittest discover -s tests`. Use unittest, not pytest. The 27 tests need no network or running server; `tests/test_server.py` drives the FastMCP app in memory through `fastmcp.Client`.
- Run one test file: `uv run python tests/test_server.py` (each test file has a `unittest.main()` guard), or `uv run python -m unittest discover -s tests -p test_rig.py`.
- Run the server over stdio: `uv run pixelcraft-mcp` or `uv run -m pixelcraft_mcp`. It blocks waiting for a client, so starting it to "check for errors" looks like a hang.
- Build: `uv build` writes the sdist and wheel to `dist/`. `uv publish` uploads to PyPI.
- Windows PowerShell quirk: unittest writes progress dots to stderr, so PowerShell can wrap the run in a `NativeCommandError` and report a nonzero exit code even when the run ends with `OK`. Read the `OK` line instead of the exit code.

## Architecture

- `src/pixelcraft_mcp/app.py` owns `mcp = FastMCP("pixelcraft_mcp", version=package_version())`, the `tool()` decorator, and `BATCH_OPS`.
- Each of the 39 tools is an async function in `tools/{canvas,inspection,export,frames,craft,rig,batch,reference}.py`, decorated as `@tool("name", InputModel, title=..., read_only=/destructive=/idempotent=/batch=)` and taking one pydantic params model.
- Every pydantic model lives in `schemas.py`; tools import them from there.
- Error contract: tool bodies raise `ValueError` or `FileNotFoundError`. `tool()` catches exceptions and returns the `"Error: ..."` text built by `preview.error_text`. Never return error strings from a tool body and never sniff `startswith("Error")`.
- For `batch=True` tools, `BATCH_OPS` stores the undecorated implementation; `batch` calls those directly and catches exceptions itself.
- The function return annotation sets the MCP outputSchema. `-> str` marks text-only tools (11 of 39). Tools that can also return an image annotate `-> Any` and build the response with `preview.result(...)`.
- Keep `import pixelcraft_mcp` light: `__init__.py` exports only `__version__` and does not import fastmcp or the server. `version.package_version()` reads the installed metadata for `pixelcraft-mcp` and returns `None` when the tree is not installed.
- Pure pixel logic lives in `core/*` (color, shading, gradient, curves, spaa, lint, grid). Static data lives in `data/*` (palettes, the `guide` text). Animation rig code is in `rig.py`.
- `files.load_canvas` returns `(path, image, before-copy)`. `preview.py` builds tool results, previews, diffs, and filmstrips. `imageops.py` and `constants.py` are small helpers.
- `server.py` is a thin entry module: it imports `mcp` from `pixelcraft_mcp.app` and imports every `pixelcraft_mcp.tools.*` module so all 39 tools register. It exposes only `mcp`, and `__main__.py` and `tests/test_server.py` import `pixelcraft_mcp.server.mcp`.
- There is no `craft.py` facade. Import the pure logic from `pixelcraft_mcp.core.*` (color, curves, gradient, grid, lint, shading, spaa) and the static content from `pixelcraft_mcp.data.*` (palettes, guides). `rig.py` stays the animation rig module (`from pixelcraft_mcp import rig`).
- The tool surface is a test contract: `tests/test_server.py` pins `EXPECTED_TOOL_COUNT = 39` and `EXPECTED_OUTPUT_SCHEMA_TOOLS = 11`, and asserts every tool has a description and a `params` input property. Update those constants when the tool set or a return annotation changes.
- Tool descriptions carry craft guidance on purpose (see `docs/design.md`); do not shorten them. `docs/tools.md` lists all 39 tools and must change with any tool change.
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
