# pixelcraft-mcp

[![ci](https://github.com/onlygummy/pixelcraft-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/onlygummy/pixelcraft-mcp/actions/workflows/ci.yml)
[![pypi](https://img.shields.io/pypi/v/pixelcraft-mcp.svg)](https://pypi.org/project/pixelcraft-mcp/)
[![downloads](https://img.shields.io/pypi/dm/pixelcraft-mcp.svg)](https://pypi.org/project/pixelcraft-mcp/)
[![license](https://img.shields.io/github/license/onlygummy/pixelcraft-mcp.svg)](https://github.com/onlygummy/pixelcraft-mcp/blob/main/LICENSE)
[![python](https://img.shields.io/pypi/pyversions/pixelcraft-mcp.svg)](https://pypi.org/project/pixelcraft-mcp/)
[![pixelcraft-mcp MCP server on Glama](https://glama.ai/mcp/servers/onlygummy/pixelcraft-mcp/badges/score.svg)](https://glama.ai/mcp/servers/onlygummy/pixelcraft-mcp)

`pixelcraft-mcp` is a local MCP server for creating pixel art with an AI model.
New artwork uses a .pixelcraft project with a true-size PNG master inside.
Pillow edits the canvas and nearest-neighbor export keeps pixels crisp.
Legacy loose PNG workflows are also supported.

The tools encode pixel-art craft, so models, including small ones, can produce
good sprites: hue-shifted shading ramps, one-call auto-shading, dithered
gradients, symmetry mirroring, text-grid drawing and reading, curated palettes,
lint, and an on-demand technique guide (`guide`), also published as the
`pixel-art` Agent Skill for clients that support MCP Skills.

## Examples

### Ember Forge

<p align="center">
  <img src="examples/forge/ember_forge@5x.gif" width="560" alt="Animated pixel-art forge at night. A blacksmith in a teal apron raises a hammer and strikes a hot metal blank, sending amber sparks past the furnace.">
</p>

A 112×72 workshop, drawn through MCP and animated in ten hand-keyed frames.
The master and timed frames live in one project. Sparks were painted into the
embedded frames with `batch(frame_index=...)`, and `check_loop` reported a clean seam.

[Open the project](examples/forge/ember_forge.pixelcraft) · [Download the GIF](examples/forge/ember_forge@5x.gif) · [View the 5×2 spritesheet](examples/forge/ember_forge_sheet.png)

### Recipes and rigs

<table>
  <tr>
    <td><img src="examples/forge/sword_materials@5x.png" width="480" alt="Three 16×16 sword sprites in wood, iron, and gold, presented on muted plum, blue, and burgundy cards."></td>
    <td><img src="examples/forge/iron_sword@5x.gif" width="120" alt="An iron sword gently tilts and floats in a twelve-frame loop."></td>
  </tr>
</table>

`render_sprite` gives wood, iron, and gold the same silhouette with different
colors and highlights. The iron variant also shows a separate
[rigged project](examples/forge/iron_sword.pixelcraft) animated with
`define_rig` and `render_motion`.

### From blockout to finished scene

<img src="examples/forge/forge_process@3x.png" width="900" alt="Three stages of the forge scene, from silhouettes to a colored room with dithered lighting, then props, glowing embers, and sparks.">

`batch` builds the silhouettes with `draw_shape`, adds dithered light with
`draw_gradient`, and places small details with `paint_grid` and `draw_pixels`.

### Verify the pixels

<table>
  <tr>
    <td><img src="examples/forge/strike_comparison@4x.png" width="408" alt="Two crops of the same hammer strike, before and after adding a bright spark burst."></td>
    <td><img src="examples/forge/forge_tile_repeat.png" width="180" alt="A three-by-three repeat of a forge floor tile with a gold inset."></td>
  </tr>
</table>

On the left, `compare_canvas` found 25 changed pixels in the spark pass, all
inside the intended area. On the right, `inspect_canvas(tile_preview=true)`
shows a 3×3 repeat with zero mismatched pixels on either opposite edge.

Rebuild the images and projects through MCP with
[`uv run python examples/forge/generate.py`](examples/forge/generate.py).

## What you need

- [uv](https://docs.astral.sh/uv/)
- An MCP client, such as Claude Code or a client that reads a JSON config

## Install

Register the server with Claude Code:

```bash
claude mcp add pixelcraft -s user -- uvx pixelcraft-mcp@latest
```

Or add it to any MCP client config:

```json
{
  "mcpServers": {
    "pixelcraft": {
      "command": "uvx",
      "args": ["pixelcraft-mcp@latest"]
    }
  }
}
```

The examples use `@latest`, which selects the newest release. To pin a release, name a version after `@`, for example `uvx pixelcraft-mcp@0.0.1`.

## Pixelcraft projects

Use `render_sprite` with `recipe={"material":"gold"}` and `name="gold sword"`
to create `gold_sword.pixelcraft`. The project stores the master and recipe
together. Inspect and edit the same path, then export PNG, GIF, or a spritesheet
when needed. Custom artwork can start with `create_canvas` and a .pixelcraft
path; existing loose assets can be copied into a project with `import_project`.

## Recipe Registry

The category-first [recipe catalog](recipes/) lives at the repository root,
not inside the installed package. The initial collection contains `human/male`,
`human/female`, and six sword types (`straight`, `broad`, `short`, `greatsword`,
`katana`, `rapier`). Each file has its own metadata, independent `style`, drawing reference, parameters,
and declarative pixel grid/palettes. Discover it with:

1. `search_recipes()` to list categories.
2. `search_recipes(category="human")` to discover styles, then filter with `style="chibi-pixel"`.
3. `get_recipe(id="human/male", revision=<revision>)` to read the reference.
4. `render_sprite(recipe_id="human/male", registry_revision=<revision>, parameters={"outfit":"green"}, name="hero")` to create a project.

The returned GitHub commit revision pins the exact recipe data; the engine caches
validated files for offline reuse. New recipes in the repository are discoverable
without publishing a new package. Legacy inline sword recipes remain supported.
See [Recipe Registry workflow](docs/tools.md#recipe-registry) for offline operation
and recipe authoring.

## Docs

- [Tools](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/tools.md): all 50 tools by group, tool discovery (13 core tools listed, the rest found with `search_tools`), and shared conventions
- [Animation](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/animation.md): rig one drawing and render a motion cycle
- [Design](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/design.md): why the server is built this way, work folder layout, and token cost
- [Developing](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/developing.md): run from source, test, and publish

## MCP directories

Browse the tools and quality score on [Glama](https://glama.ai/mcp/servers/onlygummy/pixelcraft-mcp), or test the server online with [MCP Inspector](https://glama.ai/mcp/inspector).
The [Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.onlygummy/pixelcraft-mcp) lists it as `io.github.onlygummy/pixelcraft-mcp`.

## License

MIT. See [LICENSE](https://github.com/onlygummy/pixelcraft-mcp/blob/main/LICENSE).

<!-- mcp-name: io.github.onlygummy/pixelcraft-mcp -->
