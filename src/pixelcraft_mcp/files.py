"""Locating canvases and rig files on disk and loading them into memory."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from PIL import Image as PILImage

_MASTER_SIZE_RE = re.compile(r"_\d+x\d+$")


def _check_component(name: str) -> None:
    if any(ch.isspace() for ch in name):
        raise ValueError(
            f"Name '{name}' contains whitespace. Use '_' instead of spaces in file "
            "and directory names, for example 'test_gem_16x16.png'."
        )


def check_name(p: Path) -> None:
    """Reject whitespace in the file or directory name `p` (use '_' instead).

    Only the leaf name is checked, so an existing ancestor path outside the
    tool's control (for example a user profile folder with a space) does not
    block reading a file.
    """
    _check_component(p.name)


def check_output_path(p: Path) -> None:
    """Check the output name and every missing parent directory it creates.

    Existing ancestors are left alone (they may be a user folder with a
    space), but a directory this call would create must follow the naming
    convention too.
    """
    _check_component(p.name)
    parent = p.parent
    missing: list[Path] = []
    while parent != parent.parent and not parent.exists():
        missing.append(parent)
        parent = parent.parent
    for directory in missing:
        _check_component(directory.name)


def resolve_canvas(path: str, *, suffix: str = ".png", must_exist: bool) -> Path:
    p = Path(path).expanduser()
    if p.suffix.lower() != suffix:
        raise ValueError(f"Path must end with '{suffix}', got '{path}'.")
    if must_exist:
        check_name(p)
        if not p.exists():
            raise FileNotFoundError(
                f"No canvas at '{p}'. Create one with create_canvas, or check the path."
            )
    else:
        check_output_path(p)
    return p


def resolve_rig(path: str, *, must_exist: bool) -> Path:
    # Not resolve_canvas(): its not-found message points at create_canvas,
    # which is the wrong advice for a rig file.
    p = Path(path).expanduser()
    if p.suffix.lower() != ".json":
        raise ValueError(f"Rig path must end with '.json', got '{path}'.")
    if must_exist:
        check_name(p)
        if not p.exists():
            raise FileNotFoundError(
                f"No rig at '{p}'. Define one with define_rig, or check the path."
            )
    else:
        check_output_path(p)
    return p


def _friendly_path(value: str) -> Path:
    """Turn a friendly name into a path: whitespace in each component becomes '_'."""
    if not value.strip():
        raise ValueError("name must not be blank.")
    raw = Path(value.replace("\\", "/"))
    return Path(*(re.sub(r"\s+", "_", part) for part in raw.parts))


def _strip_ext(p: Path, ext: str) -> Path:
    return p.with_suffix("") if p.suffix.lower() == ext.lower() else p


def named_output(
    name: str | None,
    *,
    tag: str,
    ext: str,
    source: Path | None = None,
    default_dir: Path | None = None,
) -> Path:
    """Build an output path from a friendly name and a naming tag.

    Whitespace in each `name` component becomes '_'. A name without a folder
    lands next to `source` (or in `default_dir`, or the current directory).
    Without `name`, the source stem is reused with any master size suffix
    (`_16x16`) removed. `tag` goes before the extension: tag='@8x' gives
    '<name>@8x.png' and tag='_16x16' gives '<name>_16x16.png'.
    """
    if name is not None:
        base = _strip_ext(_friendly_path(name), ext)
    elif source is not None:
        base = Path(_MASTER_SIZE_RE.sub("", source.stem))
    else:
        raise ValueError("Provide a path or a name for the output file.")
    out_name = f"{base.name}{tag}{ext}"
    if base.parent != Path("."):
        return base.with_name(out_name)
    directory = default_dir
    if directory is None and source is not None:
        directory = source.parent
    return (directory or Path(".")) / out_name


def resolve_output(
    out_path: str | None,
    name: str | None,
    *,
    source: Path | None,
    tag: str,
    ext: str,
) -> Path:
    """Resolve an output file from an explicit path or a friendly base name.

    Pass at most one of `out_path` and `name`; with neither, an export derives
    the base name from `source`. The result is checked like any other output
    path and must end in `ext`.
    """
    if out_path is not None and name is not None:
        raise ValueError("Pass either an explicit path or a name, not both.")
    if out_path is not None:
        return resolve_canvas(out_path, suffix=ext, must_exist=False)
    candidate = named_output(name, tag=tag, ext=ext, source=source)
    return resolve_canvas(str(candidate), suffix=ext, must_exist=False)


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
