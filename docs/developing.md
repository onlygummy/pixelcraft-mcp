# Develop from source

This page shows how to run `pixelcraft-mcp` from a checkout, test it, and
build a release.

## Before you start

- [uv](https://docs.astral.sh/uv/)
- A checkout of this repository

## Run from source

Install dependencies:

```bash
uv sync
```

Run the server:

```bash
uv run pixelcraft-mcp
```

Or run the module:

```bash
uv run -m pixelcraft_mcp
```

Run the unit tests:

```bash
uv run python -m unittest discover -s tests
```

CI runs the same tests and `uv build` on Ubuntu and Windows with Python 3.11
and 3.14 (`.github/workflows/ci.yml`).

## Build and publish

`uv build` writes the sdist and wheel to `dist/`. `uv publish` uploads them to
PyPI using a token or trusted publishing.

```bash
uv build
uv publish
```

## Source layout

The package lives in `src/pixelcraft_mcp/` with `tools/`, `core/`, `data/`,
`schemas.py`, `preview.py`, `files.py`, `app.py` (the FastMCP instance and
`tool()` decorator), `server.py` (imports every tool module and exposes the
ready `mcp`), and `rig.py`.
