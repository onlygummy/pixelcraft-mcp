# pixelcraft-mcp

[![ci](https://github.com/onlygummy/pixelcraft-mcp/actions/workflows/ci.yml/badge.svg)](https://github.com/onlygummy/pixelcraft-mcp/actions/workflows/ci.yml)
[![pypi](https://img.shields.io/pypi/v/pixelcraft-mcp.svg)](https://pypi.org/project/pixelcraft-mcp/)
[![downloads](https://img.shields.io/pypi/dm/pixelcraft-mcp.svg)](https://pypi.org/project/pixelcraft-mcp/)
[![license](https://img.shields.io/github/license/onlygummy/pixelcraft-mcp.svg)](LICENSE)
[![python](https://img.shields.io/pypi/pyversions/pixelcraft-mcp.svg)](https://pypi.org/project/pixelcraft-mcp/)

`pixelcraft-mcp` is a local MCP server for creating pixel art with an AI model.
Canvases are ordinary PNG files on disk, edited with Pillow; one canvas pixel
is one image pixel, and exports upscale with nearest-neighbor so pixels stay
crisp. No paid software or external apps are needed.

The tools encode pixel-art craft, so models, including small ones, can produce
good sprites: hue-shifted shading ramps, one-call auto-shading, dithered
gradients, symmetry mirroring, text-grid drawing and reading, curated palettes,
lint, and an on-demand technique guide (`guide`).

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

The examples use `@latest`, which selects the newest release. To pin a
release, name a version after `@`, for example `uvx pixelcraft-mcp@0.0.1`.

## First run

Ask your model to call `guide` first. With `topic='workflow'` it
describes the stages: size, palette, silhouette, flats, shading, details,
finish. Other topics cover sizing, color, shading, dithering, materials,
characters, scenes, and animation.

Clients that support MCP Skills can discover the `pixel-art` skill, which
carries the same topics and palettes; `guide` stays available as a tool in
every client.

A typical session:

1. `create_canvas` creates a PNG, for example 48x48 pixels.
2. `batch` draws a stage in one call. Add `preview: true` to any mutating
   call to see the result, or `preview_diff: true` to see only what changed.
3. `view_canvas` inspects the canvas; `grid: true` adds labeled 8px
   coordinate gridlines.
4. `export_png` writes a nearest-neighbor upscaled PNG. For animation,
   use `export_gif` or `export_spritesheet`.

## Docs

- [Tools](docs/tools.md): all 41 tools by group, and shared conventions
- [Animation](docs/animation.md): rig one drawing and render a motion cycle
- [Design](docs/design.md): why the server is built this way, and token cost
- [Developing](docs/developing.md): run from source, test, and publish

## License

MIT. See [LICENSE](LICENSE).
