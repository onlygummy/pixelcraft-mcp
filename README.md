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

<table>
  <tr>
    <td><img src="https://raw.githubusercontent.com/onlygummy/pixelcraft-mcp/main/examples/knight_run/knight_run@6x.gif" width="210" alt="Knight Run, a steel-blue armored knight with a red-orange plume running in a 10-frame loop"></td>
    <td><img src="https://raw.githubusercontent.com/onlygummy/pixelcraft-mcp/main/examples/knight_run/knight_run_sheet.png" width="420" alt="Knight Run spritesheet, 10 frames of the steel-blue armored knight running in one row"></td>
  </tr>
  <tr>
    <td><img src="https://raw.githubusercontent.com/onlygummy/pixelcraft-mcp/main/examples/workroom_3d/workroom_3d_still@5x.png" width="210" alt="Workroom 3D, an isometric cutaway office with grey-blue walls, night windows, a wooden desk and monitor, blue chair, purple-red bookshelf, blue rug on a reddish floor, wall poster, and potted plant on a dark purple background"></td>
    <td><img src="https://raw.githubusercontent.com/onlygummy/pixelcraft-mcp/main/examples/workroom_3d/workroom_3d_animation@5x.gif" width="210" alt="Workroom 3D animation, the same isometric cutaway office looping"></td>
  </tr>
</table>

Both pieces were drawn with the server's tools and follow the default work folder layout. Example
file names were chosen explicitly, so a master and its exports can use different base names
(`knight_sheet_112x48.png` and `knight_run@6x.gif`, `workroom_master_96x96.png` and
`workroom_3d_still@5x.png`). `examples/knight_run/` holds `knight_sheet_112x48.png`,
`knight_rig.json`, `knight_run@6x.gif`, `knight_run_sheet.png`, and `frames/knight_run_f00.png`
through `knight_run_f09.png`. `examples/workroom_3d/` holds `workroom_master_96x96.png`,
`workroom_3d_still@5x.png`, `workroom_3d_animation@5x.gif`, and `frames/workroom_3d_f00.png`
through `workroom_3d_f07.png`.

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

## Docs

- [Tools](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/tools.md): all 48 tools by group, tool discovery (13 core tools listed, the rest found with `search_tools`), and shared conventions
- [Animation](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/animation.md): rig one drawing and render a motion cycle
- [Design](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/design.md): why the server is built this way, work folder layout, and token cost
- [Developing](https://github.com/onlygummy/pixelcraft-mcp/blob/main/docs/developing.md): run from source, test, and publish

## MCP directories

Browse the tools and quality score on [Glama](https://glama.ai/mcp/servers/onlygummy/pixelcraft-mcp), or test the server online with [MCP Inspector](https://glama.ai/mcp/inspector).
The [Official MCP Registry](https://registry.modelcontextprotocol.io/v0.1/servers?search=io.github.onlygummy/pixelcraft-mcp) lists it as `io.github.onlygummy/pixelcraft-mcp`.

## License

MIT. See [LICENSE](https://github.com/onlygummy/pixelcraft-mcp/blob/main/LICENSE).

<!-- mcp-name: io.github.onlygummy/pixelcraft-mcp -->
