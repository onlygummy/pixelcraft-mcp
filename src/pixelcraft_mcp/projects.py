"""Versioned single-file sprite projects. Archive members are never extracted."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from shutil import copyfileobj
from tempfile import NamedTemporaryFile
from typing import Annotated, Any, Literal
from zipfile import ZIP_STORED, BadZipFile, ZipFile, ZipInfo

from PIL import Image
from pydantic import BaseModel, ConfigDict, Field

from pixelcraft_mcp.constants import MAX_DIM, MAX_FRAMES

PROJECT_SUFFIX = ".pixelcraft"
_MAX_MANIFEST = 256 * 1024
_MAX_PNG = 5 * 1024 * 1024
_MAX_PROJECT = 128 * 1024 * 1024


class ProjectManifest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    version: Literal[1]
    recipe: dict[str, Any] | None = None
    rig: dict[str, Any] | None = None
    durations_ms: list[Annotated[int, Field(ge=20, le=5000)]] = Field(
        default_factory=list, max_length=MAX_FRAMES
    )


def is_project(path: str | Path) -> bool:
    return Path(path).suffix.lower() == PROJECT_SUFFIX


def _frame_name(index: int) -> str:
    return f"frames/{index:03d}.png"


def _manifest(archive: ZipFile) -> ProjectManifest:
    entries = archive.infolist()
    if len(entries) > MAX_FRAMES + 2:
        raise ValueError("Too many members in the Pixelcraft project.")
    by_name = {entry.filename: entry for entry in entries}
    info = by_name.get("project.json")
    if info is None or info.file_size > _MAX_MANIFEST:
        raise ValueError("Missing or oversized Pixelcraft project manifest.")
    manifest = ProjectManifest.model_validate_json(archive.read(info))
    expected = {"project.json", "canvas.png"}
    expected.update(_frame_name(index) for index in range(len(manifest.durations_ms)))
    if set(by_name) != expected or len(by_name) != len(entries):
        raise ValueError("Pixelcraft project has missing, duplicate, or unknown members.")
    if any(entry.file_size > _MAX_PNG for entry in entries):
        raise ValueError("A Pixelcraft project member exceeds the size limit.")
    if sum(entry.file_size for entry in entries) > _MAX_PROJECT:
        raise ValueError("Pixelcraft project exceeds the 128 MiB archive limit.")
    return manifest


def _decode(archive: ZipFile, name: str) -> Image.Image:
    with archive.open(name) as member, Image.open(member, formats=["PNG"]) as img:
        _check_size(img)
        return img.convert("RGBA")


def _check_size(img: Image.Image) -> None:
    if max(img.size) > MAX_DIM:
        raise ValueError(f"Project canvases and frames are limited to {MAX_DIM}x{MAX_DIM}.")


def read_project(path: Path) -> tuple[ProjectManifest, Image.Image]:
    try:
        with ZipFile(path) as archive:
            return _manifest(archive), _decode(archive, "canvas.png")
    except BadZipFile as exc:
        raise ValueError(f"Invalid Pixelcraft project at '{path}'.") from exc


def project_manifest(path: Path) -> ProjectManifest:
    try:
        with ZipFile(path) as archive:
            return _manifest(archive)
    except BadZipFile as exc:
        raise ValueError(f"Invalid Pixelcraft project at '{path}'.") from exc


def check_frame_budget(size: tuple[int, int], count: int) -> None:
    if size[0] * size[1] * count * 4 > _MAX_PROJECT:
        raise ValueError("Project animation exceeds the 128 MiB decoded frame limit.")


def read_animation(
    path: Path, *, max_frames: int = MAX_FRAMES
) -> tuple[list[Image.Image], list[int]]:
    try:
        with ZipFile(path) as archive:
            manifest = _manifest(archive)
            if len(manifest.durations_ms) > max_frames:
                raise ValueError(
                    f"This animation supports at most {max_frames} frames per request."
                )
            frames = []
            pixels = 0
            for index in range(len(manifest.durations_ms)):
                frame = _decode(archive, _frame_name(index))
                pixels += frame.width * frame.height
                check_frame_budget((pixels, 1), 1)
                frames.append(frame)
    except BadZipFile as exc:
        raise ValueError(f"Invalid Pixelcraft project at '{path}'.") from exc
    if not frames:
        raise ValueError(
            "Project has no animation frames. Use render_motion or import frames first."
        )
    if len({img.size for img in frames}) != 1:
        raise ValueError("Project animation frames must have the same dimensions.")
    return frames, manifest.durations_ms


def read_animation_snapshot(path: Path) -> tuple[list[Image.Image], ProjectRevision]:
    """Read alignment inputs together with the revision they describe."""
    revision = _revision(path)
    if revision is None:
        raise FileNotFoundError(path)
    frames, _ = read_animation(path)
    if _revision(path) != revision:
        raise ValueError("The project changed while reading frames. Reopen it and retry.")
    return frames, revision


def project_revision_token(revision: ProjectRevision) -> str:
    """Encode the file identity without exposing filesystem metadata to clients."""
    return sha256(repr(revision).encode("ascii")).hexdigest()


def read_project_frames(
    path: Path, indices: Sequence[int], *, expected_token: str | None = None
) -> tuple[ProjectManifest, dict[int, Image.Image], ProjectRevision]:
    """Read only the requested frames and record the revision for a later save."""
    revision = _revision(path)
    if revision is None:
        raise FileNotFoundError(path)
    if expected_token is not None and project_revision_token(revision) != expected_token:
        raise ValueError(
            "Alignment plan is stale. Run plan_frame_alignment again. No frames were saved."
        )
    try:
        with ZipFile(path) as archive:
            manifest = _manifest(archive)
            count = len(manifest.durations_ms)
            if any(index < 0 or index >= count for index in indices):
                raise ValueError(
                    f"Invalid frame index. This project has {count} frames (zero-based)."
                )
            images = {}
            pixels = 0
            for index in indices:
                if index in images:
                    continue
                img = _decode(archive, _frame_name(index))
                pixels += img.width * img.height
                check_frame_budget((pixels, 1), 1)
                images[index] = img
    except BadZipFile as exc:
        raise ValueError(f"Invalid Pixelcraft project at '{path}'.") from exc
    if _revision(path) != revision:
        raise ValueError("The project changed while reading frames. Reopen it and retry.")
    return manifest, images, revision


def _write_png(archive: ZipFile, name: str, img: Image.Image) -> None:
    _check_size(img)
    with BytesIO() as data:
        img.save(data, format="PNG")
        archive.writestr(name, data.getvalue())


def _copy_member(source: ZipFile, target: ZipFile, name: str) -> None:
    with source.open(name) as reader, target.open(ZipInfo(name), "w") as writer:
        copyfileobj(reader, writer)


def _write_members(
    archive: ZipFile,
    source: ZipFile | None,
    *,
    canvas: Image.Image | None,
    recipe: dict | None,
    rig: dict | None,
    frames: Sequence[Image.Image] | None,
    durations_ms: list[int] | None,
    frame_updates: Mapping[int, Image.Image] | None,
) -> None:
    previous = _manifest(source) if source is not None else ProjectManifest(version=1)
    manifest = ProjectManifest(
        version=1,
        recipe=previous.recipe if recipe is None else recipe,
        rig=previous.rig if rig is None else rig,
        durations_ms=previous.durations_ms if frames is None else (durations_ms or []),
    )
    if frame_updates is not None:
        if source is None or frames is not None:
            raise ValueError(
                "Frame edits require an existing project and cannot replace the animation."
            )
        if any(index < 0 or index >= len(previous.durations_ms) for index in frame_updates):
            raise ValueError("Cannot save a frame outside the animation.")
    if frames is not None:
        if len(frames) != len(manifest.durations_ms):
            raise ValueError("Provide one duration per frame.")
        if len({img.size for img in frames}) > 1:
            raise ValueError("Project animation frames must have matching dimensions.")
        if frames:
            check_frame_budget(frames[0].size, len(frames))
    if manifest.rig is not None:
        # A project rig always refers to its embedded master, never an external path.
        manifest = manifest.model_copy(
            update={"rig": {k: v for k, v in manifest.rig.items() if k != "source"}}
        )
    if canvas is not None:
        _write_png(archive, "canvas.png", canvas)
    elif source is not None:
        _copy_member(source, archive, "canvas.png")
    else:
        raise ValueError("A new project needs a master canvas.")
    if frames is not None:
        for index, frame in enumerate(frames):
            _write_png(archive, _frame_name(index), frame)
    elif source is not None:
        for index in range(len(manifest.durations_ms)):
            name = _frame_name(index)
            updated = frame_updates.get(index) if frame_updates is not None else None
            if updated is None:
                _copy_member(source, archive, name)
                continue
            with source.open(name) as member, Image.open(member, formats=["PNG"]) as original:
                if updated.size != original.size:
                    raise ValueError("Frame edits must preserve frame dimensions.")
            _write_png(archive, name, updated)
    archive.writestr("project.json", json.dumps(manifest.model_dump(exclude_none=True), indent=2))
    _manifest(archive)


ProjectRevision = tuple[int, int, int, int, int]


def _revision(path: Path) -> ProjectRevision | None:
    try:
        info = path.stat()
    except FileNotFoundError:
        return None
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def write_project(
    path: Path,
    *,
    canvas: Image.Image | None = None,
    recipe: dict | None = None,
    rig: dict | None = None,
    frames: Sequence[Image.Image] | None = None,
    durations_ms: list[int] | None = None,
    replace: bool = False,
    frame_updates: Mapping[int, Image.Image] | None = None,
    expected_revision: ProjectRevision | None = None,
) -> None:
    """Atomically update the container, preserving members not being changed."""
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    original = _revision(path)
    if expected_revision is not None and original != expected_revision:
        raise ValueError("The project changed since its frames were read. Reopen it and retry.")
    temp_path: Path | None = None

    def write_members(archive: ZipFile, source: ZipFile | None) -> None:
        _write_members(
            archive,
            source,
            canvas=canvas,
            recipe=recipe,
            rig=rig,
            frames=frames,
            durations_ms=durations_ms,
            frame_updates=frame_updates,
        )

    try:
        with NamedTemporaryFile(dir=path.parent, prefix=".pixelcraft-", delete=False) as temp:
            temp_path = Path(temp.name)
        with ZipFile(temp_path, "w", compression=ZIP_STORED) as archive:
            if original is not None and not replace:
                with ZipFile(path) as source:
                    write_members(archive, source)
            else:
                write_members(archive, None)
        if original != _revision(path):
            raise ValueError("The project changed while saving. Reopen it and retry.")
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)
