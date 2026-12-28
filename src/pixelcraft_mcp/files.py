"""Locating canvases and rig files on disk and loading them into memory."""

from __future__ import annotations

import re
from collections.abc import Generator, Iterable
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from PIL import Image as PILImage

from pixelcraft_mcp.constants import MAX_FRAMES
from pixelcraft_mcp.projects import (
    PROJECT_SUFFIX,
    is_project,
    read_animation,
    read_project,
    write_project,
)

_MASTER_SIZE_RE = re.compile(r"_\d+x\d+$")


@dataclass
class _CanvasEntry:
    path: Path
    current: PILImage.Image
    before: PILImage.Image | None
    dirty: bool = False
    replace_project: bool = False


class _CanvasSession:
    """Request-scoped canvas cache for batch and finish_piece.

    Operations hand off edits in memory instead of decoding and encoding the
    PNG on every step. load() returns a working copy so a failed operation
    cannot leave partial mutations in the cached canvas; save() stores a fresh
    copy, and flush() writes each dirty file once at session exit.
    """

    def __init__(self, frame: tuple[Path, PILImage.Image] | None = None) -> None:
        self._entries: dict[str, _CanvasEntry] = {}
        self._frame_key: str | None = None
        if frame is not None:
            path, image = frame
            self._frame_key = self._key(path)
            self._entries[self._frame_key] = _CanvasEntry(path, image, image)

    @staticmethod
    def _key(p: Path) -> str:
        return str(p.resolve())

    def has(self, p: Path) -> bool:
        return self._key(p) in self._entries

    def load(self, p: Path) -> tuple[PILImage.Image, PILImage.Image | None]:
        key = self._key(p)
        entry = self._entries.get(key)
        if entry is None:
            img = _open_canvas(p)
            before = img.copy()
            self._entries[key] = _CanvasEntry(p, img.copy(), before)
            return img, before
        return entry.current.copy(), entry.before

    def save(self, p: Path, img: PILImage.Image, *, replace_project: bool) -> None:
        key = self._key(p)
        if self._frame_key is not None:
            if key != self._frame_key or replace_project:
                raise ValueError("A frame batch can write only the selected frame.")
            if img.size != self._entries[key].current.size:
                raise ValueError("Frame edits must preserve frame dimensions.")
        entry = self._entries.get(key)
        if entry is None:
            self._entries[key] = _CanvasEntry(
                p, img.copy(), None, dirty=True, replace_project=replace_project
            )
        else:
            entry.current = img.copy()
            entry.dirty = True
            entry.replace_project |= replace_project

    def flush(self) -> None:
        if self._frame_key is not None:
            return  # The frame caller saves the embedded member atomically.
        for entry in self._entries.values():
            if not entry.dirty:
                continue
            entry.path.parent.mkdir(parents=True, exist_ok=True)
            _write_canvas(entry.path, entry.current, replace_project=entry.replace_project)
            entry.dirty = False


_CANVAS_SESSION: ContextVar[_CanvasSession | None] = ContextVar(
    "pixelcraft_canvas_session", default=None
)


@contextmanager
def canvas_session(
    *, frame: tuple[Path, PILImage.Image] | None = None
) -> Generator[_CanvasSession]:
    """Cache canvas load/save for a composite tool call.

    Nested sessions reuse the active cache, so finish_piece inside batch keeps
    one in-memory copy and flushes only when the outer call exits.
    """
    existing = _CANVAS_SESSION.get()
    if existing is not None:
        if frame is not None:
            raise ValueError("Cannot start a frame batch inside another canvas session.")
        yield existing
        return
    session = _CanvasSession(frame)
    token = _CANVAS_SESSION.set(session)
    try:
        yield session
    finally:
        try:
            session.flush()
        finally:
            _CANVAS_SESSION.reset(token)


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
    if p.suffix.lower() != suffix and not (suffix == ".png" and is_project(p)):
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
        if Path(out_path).suffix.lower() != ext:
            raise ValueError(f"Path must end with '{ext}', got '{out_path}'.")
        return resolve_canvas(out_path, suffix=ext, must_exist=False)
    candidate = named_output(name, tag=tag, ext=ext, source=source)
    return resolve_canvas(str(candidate), suffix=ext, must_exist=False)


def load_canvas(path: str) -> tuple[Path, PILImage.Image, PILImage.Image | None]:
    """Load a canvas as RGBA, plus a pristine copy taken before any edits.

    Inside an active canvas_session() this returns a working copy of the
    in-memory canvas and the session's pre-edit snapshot, without touching the
    PNG again. Outside a session the image is opened from disk and the copy
    feeds preview_diff. Tools that rebind the image to a new object
    (transform/resize/scale) keep the old snapshot, so the diff sees a size
    mismatch and falls back to a full preview, which is right since everything
    moved.
    """
    session = _CANVAS_SESSION.get()
    if session is not None:
        p = resolve_canvas(path, must_exist=False)
        if session.has(p):
            img, before = session.load(p)
            return p, img, before
    p = resolve_canvas(path, must_exist=True)
    if session is not None:
        img, before = session.load(p)
        return p, img, before
    img = _open_canvas(p)
    return p, img, img.copy()


def canvas_exists(p: Path) -> bool:
    """True when a canvas is on disk or pending in the active session."""
    session = _CANVAS_SESSION.get()
    return p.exists() or (session is not None and session.has(p))


def save_canvas(p: Path, img: PILImage.Image, *, replace_project: bool = False) -> None:
    """Write an edited canvas, deferring to the session cache when active."""
    session = _CANVAS_SESSION.get()
    if session is None:
        _write_canvas(p, img, replace_project=replace_project)
    else:
        session.save(p, img, replace_project=replace_project)


def _open_canvas(path: Path) -> PILImage.Image:
    if is_project(path):
        return read_project(path)[1]
    with PILImage.open(path) as img:
        return img.convert("RGBA")


def _write_canvas(path: Path, img: PILImage.Image, *, replace_project: bool) -> None:
    if is_project(path):
        write_project(path, canvas=img, replace=replace_project)
    else:
        img.save(path)


def project_path(path: str, *, must_exist: bool) -> Path:
    return resolve_canvas(path, suffix=PROJECT_SUFFIX, must_exist=must_exist)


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


def load_animation_frames(
    project: str | None,
    frame_paths: list[str] | None,
    *,
    max_frames: int = MAX_FRAMES,
) -> tuple[list[PILImage.Image], list[str], list[int] | None]:
    if project is not None:
        frames, durations = read_animation(
            project_path(project, must_exist=True), max_frames=max_frames
        )
        return frames, [f"frame_{index:03d}" for index in range(len(frames))], durations
    if not frame_paths:
        raise ValueError("Provide a project or frame_paths.")
    return load_frames(frame_paths), frame_paths, None
