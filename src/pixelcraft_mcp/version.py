"""Installed package version lookup."""

from __future__ import annotations

from importlib import metadata


def package_version() -> str | None:
    """Installed distribution version, or None when run from an uninstalled tree."""
    try:
        return metadata.version("pixelcraft-mcp")
    except metadata.PackageNotFoundError:
        return None
