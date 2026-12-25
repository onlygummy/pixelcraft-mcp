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
lint, and an on-demand technique guide (`guide`), also published as the
`pixel-art` Agent Skill for clients that support MCP Skills.

## Examples

<table>
  <tr>
    <td><img src="examples/amber_shrine@4x.png" width="420" alt="Amber Shrine, a torii gate on a mountain lake at golden hour with maple foliage, a stone lantern, and a stone path"></td>
    <td><img src="examples/kitsune_guardian@4x.png" width="210" alt="Kitsune Guardian, a white three-tailed fox spirit with a red bib, gold bell, and floating lantern"></td>
  </tr>
</table>

Both pieces were drawn with the server's tools. The `@4x` files are nearest-neighbor
exports of the masters in `examples/`: `amber_shrine_160x120.png` and
`kitsune_guardian_64x64.png`.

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

## Docs

- [Tools](docs/tools.md): all 42 tools by group, and shared conventions
- [Animation](docs/animation.md): rig one drawing and render a motion cycle
- [Design](docs/design.md): why the server is built this way, and token cost
- [Developing](docs/developing.md): run from source, test, and publish

## License

MIT. See [LICENSE](LICENSE).

<!-- mcp-name: io.github.onlygummy/pixelcraft-mcp -->
