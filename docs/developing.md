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

Publishing runs when you push a version tag. `.github/workflows/publish.yml`
builds the sdist and wheel with `uv build`, uploads them to PyPI with
`uv publish` through PyPI Trusted Publishing (no token), then creates the
GitHub release for the tag.

The tag must match the version in `pyproject.toml`: `v` followed by
`uv version --short`. If they differ, the workflow fails before it builds.

### Before your first publish

Add a pending trusted publisher on PyPI: owner `onlygummy`, repository
`pixelcraft-mcp`, workflow `publish.yml`, environment `pypi`.

### Publish a version

Replace `VERSION` with the version in `pyproject.toml` (for example, `0.0.1`
gives the tag `v0.0.1`):

```bash
git tag "vVERSION"
git push origin "vVERSION"
```

For a local check, `uv build` writes the sdist and wheel to `dist/`. Running
`uv publish` by hand needs a PyPI token.

## Source layout

The package lives in `src/pixelcraft_mcp/` with `tools/`, `core/`, `data/`,
`schemas/` (input and result models, one module per tool module plus `base.py`;
`__init__.py` re-exports every name), `preview.py` (preview rendering and the
`ToolResult` envelope), `files.py`, `skills.py` (the `pixel-art` Agent Skill
built from the shared guide and palette data), `app.py` (the FastMCP instance
and `tool()` decorator), `server.py` (imports every tool module and exposes the
ready `mcp`), and `rig.py`.
