"""Compact quality review attached to every canvas edit.

The review runs the same lint rules as the lint tool, so a drawing call reports
its score, issues, and any safe fix that is ready to send without spending an
extra round trip on the lint tool. It is read-only: the canvas is never
modified here.
"""

from __future__ import annotations

from typing import Any, cast

from PIL import Image as PILImage

from pixelcraft_mcp.core.lint import NO_ISSUES_NOTE, lint

# Same coverage band the linter treats as a half-finished outline.
PARTIAL_OUTLINE_MIN = 0.35
PARTIAL_OUTLINE_MAX = 0.8


def _suggestions(report: dict[str, object]) -> list[dict[str, Any]]:
    """Deterministic fixes ready to send as batch operations."""
    suggest: list[dict[str, Any]] = []
    if report["near_duplicates"] or report["strays"]:
        # Safe cleanup: merge near-duplicate colors and clean stray specks.
        suggest.append({"op": "lint", "params": {"fix": True}})
    coverage = report["outline_coverage"]
    if isinstance(coverage, float) and PARTIAL_OUTLINE_MIN <= coverage <= PARTIAL_OUTLINE_MAX:
        # The piece has some outline; committing to a full one is the usual fix.
        suggest.append({"op": "outline_sprite", "params": {}})
    return suggest


def review_canvas(img: PILImage.Image, max_colors: int = 16) -> dict[str, Any] | None:
    """Compact review payload for an edited canvas, or None when it is empty.

    `issues` omits the linter's "all clean" note so a clean piece reports an
    empty list; `suggest` is only present when a ready-to-send fix exists.
    """
    report = lint(img, max_colors)
    if report["colors"] == 0:
        return None
    issues = [issue for issue in cast(list[str], report["issues"]) if issue != NO_ISSUES_NOTE]
    payload: dict[str, Any] = {
        "score": report["score"],
        "colors": report["colors"],
        "issues": issues,
    }
    suggest = _suggestions(report)
    if suggest:
        payload["suggest"] = suggest
    return payload
