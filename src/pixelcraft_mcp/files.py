"""Locating canvases and rig files on disk and loading them into memory."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import Any

from PIL import Image as PILImage


def resolve_canvas(path: str, *, suffix: str = ".png", must_exist: bool) -> Path:
    p = Path(path).expanduser()
    if p.suffix.lower() != suffix:
        raise ValueError(f"Path must end with '{suffix}', got '{path}'.")
    if must_exist and not p.exists():
        raise FileNotFoundError(
            f"No canvas at '{p}'. Create one with create_canvas, or check the path."
        )
    return p


def resolve_rig(path: str, *, must_exist: bool) -> Path:
    # Not resolve_canvas(): its not-found message points at create_canvas,
    # which is the wrong advice for a rig file.
    p = Path(path).expanduser()
    if p.suffix.lower() != ".json":
        raise ValueError(f"Rig path must end with '.json', got '{path}'.")
    if must_exist and not p.exists():
        raise FileNotFoundError(f"No rig at '{p}'. Define one with define_rig, or check the path.")
    return p


def load_canvas(path: str) -> tuple[Path, PILImage.Image, PILImage.Image]:
    """Load a canvas as RGBA, plus a pristine copy taken before any edits.

    The copy feeds preview_diff. Tools that rebind the image to a new object
    (transform/resize/scale) keep the old copy, so the diff sees a size mismatch
    and falls back to a full preview, which is right since everything moved.
    """
    p = resolve_canvas(path, must_exist=True)
    img = PILImage.open(p).convert("RGBA")
    return p, img, img.copy()


def canvas_pixels(img: PILImage.Image) -> Iterable[Any]:
    """Flat pixel sequence: RGBA tuples for canvases, ints for L/1 masks.

    get_flattened_data() replaces getdata(), which Pillow 12 deprecated.
    """
    getter = getattr(img, "get_flattened_data", None)
    data: Any = getter() if getter is not None else img.getdata()
    return data


def load_frames(frame_paths: list[str]) -> list[PILImage.Image]:
    """Load animation frames and refuse mixed canvas sizes up front."""
    frames = [load_canvas(fp)[1] for fp in frame_paths]
    sizes = {f.size for f in frames}
    if len(sizes) > 1:
        raise ValueError(
            f"All frames must be the same size; got {sorted(sizes)}. "
            "Resize or recreate the mismatched frames first."
        )
    return frames
