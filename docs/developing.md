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
and 3.14, and a separate `lint` job runs `ruff check`, `ruff format --check`,
and `ty check` on Linux with Python 3.14 (`.github/workflows/ci.yml`).

## Lint, format, and type check

`uv sync` installs the `dev` dependency group: ruff (linter and formatter) and
ty (type checker). Ruff is configured in `pyproject.toml` under `[tool.ruff]`
with line length 100 and an explicit rule selection, so a ruff upgrade cannot
silently change the rule set. ty is configured under `[tool.ty]`.

Run the checks, then apply fixes or formatting:

```bash
uv run ruff check
uv run ruff check --fix
uv run ruff format
uv run ruff format --check
uv run ty check
```

`ruff format --check` also checks the Python code blocks in the Markdown docs.

## Build and publish

Publishing runs when you push a version tag. In `.github/workflows/publish.yml`,
the `build` job checks the tag against the version, runs the test suite
(`uv run --locked python -m unittest discover -s tests`), builds the sdist and
wheel with `uv build`, and uploads `dist/`; `publish` runs `uv publish` through
PyPI Trusted Publishing (no token) and creates the GitHub release. A final
`registry` job publishes `server.json` to the Official MCP Registry with
`mcp-publisher`, pinned via `MCP_PUBLISHER_VERSION` and verified with cosign,
and logs in with GitHub OIDC (no token).

The tag must match the version in `pyproject.toml`: `v` followed by
`uv version --short`. If they differ, the workflow fails before it builds.

### Before your first publish

Add a pending trusted publisher on PyPI: owner `onlygummy`, repository
`pixelcraft-mcp`, workflow `publish.yml`, environment `pypi`.

The `registry` job needs no setup. It authenticates as the repo's GitHub owner,
so keep `server.json` and the `mcp-name` marker in `README.md` matching the
package name and version (`tests/test_packaging.py` checks this).

### Publish a version

Before you tag a release:

1. Bump the version in `pyproject.toml` and in both `version` fields of
   `server.json`.
2. Refresh `uv.lock`, for example with `uv lock` or `uv version VERSION`.
3. Update the version note in `AGENTS.md`.
4. Run the tests. `tests/test_packaging.py` enforces that `server.json` matches
   `pyproject.toml`:

   ```bash
   uv run python -m unittest discover -s tests
   ```

Then tag and push. Replace `VERSION` with the version in `pyproject.toml` (for
example, `0.0.1` gives the tag `v0.0.1`):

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
`ToolResult` envelope), `files.py`, `skills.py` (builds the `pixel-art` Agent
Skill with `Skill.from_files` from the packaged Markdown plus a
`references/palettes.md` generated from `PALETTES`), `app.py` (the FastMCP
instance and `tool()` decorator), `server.py` (imports every tool module and
exposes the ready `mcp`), `imageops.py` (typed pixel accessors `load_pixels`,
`load_mask_pixels`, and `color_counts`, used in place of Pillow's `load()` and
`getpixel`), and `rig.py`.

The craft guide's canonical source is Markdown packaged inside the module at
`data/skills/pixel-art/`: `SKILL.md` (frontmatter `name` and `description`,
then the workflow body) and `references/<topic>.md` for the 8 topics.
`data/guides.py` loads them with `importlib.resources` and exposes
`SKILL_NAME`, `SKILL_DESCRIPTION`, `skill_files()`, and the `GUIDES` and
`GUIDE_TOPICS` API the `guide` tool reads; `GUIDES["workflow"]` is the
`SKILL.md` body. Because the files live under the module root, `uv build` ships
them in the wheel; `tests/test_packaging.py` builds a wheel and checks every
skill Markdown file is inside with matching contents. `references/palettes.md`
is generated at startup from `PALETTES` rather than stored as a file.

## Naming files

Use these rules for every file and directory name in the repo:

- No file or directory name contains a space, in any extension. Use `_` instead,
  for example `sprite_rig.json` or `walk_cycle.gif`.
- A pixel art master (the true-size canvas) is named
  `<name>_<width>x<height>.<ext>`, for example `test_gem_16x16.png` or
  `hero_32x32.png`.
- A scaled export is named `<name>@<n>x.<ext>`, where `n` is the upscale factor
  and matches the `scale` or `export_scale` parameter, for example
  `test_gem@8x.png`.

`@` is reserved for scale factors, so master names never use it for dimensions.

Tools can build these names from a friendly base name. Pass `name` (or
`export_name` on `finish_piece`) and `files.named_output` turns whitespace in
every component into `_`, then appends the tag before the extension:
`create_canvas` adds `_<width>x<height>`, `export_png` and `export_gif` add
`@<scale>x` (`.png` or `.gif`), `finish_piece` adds `@<export_scale>x.png`,
and `export_spritesheet` adds `_sheet`. So `name='my hero'` gives `my_hero_32x32.png` at 32x32 and
`my_hero@8x.png` at scale 8. Pass either a path or a name, not both. A name
without a folder lands next to the source canvas or first frame. With neither,
an export derives the base name from the source or first frame, with any
`_<w>x<h>` master suffix removed.

The tools enforce the no-whitespace rule. An output path, and every missing
parent directory the call would create, is checked by `files.check_output_path`;
reading an existing file checks only the file name through `files.check_name`.
A whitespace name raises `ValueError` with `Name '<name>' contains whitespace.
Use '_' instead of spaces in file and directory names, for example
'test_gem_16x16.png'.`

When the user has not chosen where files go, the default work-folder layout
puts the master, scaled exports, spritesheet, and rig JSON in the work folder
root and frame PNGs in `frames/` beside the master, or `<name>_frames/` when
one folder holds several pieces. Explicit user paths always win. See
[Work folder layout](design.md#work-folder-layout).
