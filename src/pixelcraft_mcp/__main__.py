"""Run the pixel art MCP server over stdio."""

from pixelcraft_mcp.server import mcp


def main() -> None:
    """Entry point for the `pixelcraft-mcp` command and `python -m pixelcraft_mcp`."""
    # The banner writes to stderr; keep the stdio stream quiet for clients.
    mcp.run(show_banner=False)


if __name__ == "__main__":
    main()
