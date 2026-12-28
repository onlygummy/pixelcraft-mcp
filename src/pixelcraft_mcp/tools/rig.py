"""Rigging and motion tools: define parts, render a cycle, inspect built-in motions."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from fastmcp.utilities.types import Image

from pixelcraft_mcp import rig
from pixelcraft_mcp.app import tool
from pixelcraft_mcp.core.motion import loop_metrics
from pixelcraft_mcp.exporting import (
    check_gif_size,
    spritesheet_layout,
    write_gif,
    write_spritesheet,
)
from pixelcraft_mcp.files import (
    check_output_path,
    load_canvas,
    project_path,
    resolve_output,
    resolve_rig,
)
from pixelcraft_mcp.preview import (
    ToolResult,
    auto_scale,
    filmstrip,
    filmstrip_layout,
    image_result,
    png_bytes,
    text_result,
)
from pixelcraft_mcp.projects import check_frame_budget, read_project, write_project
from pixelcraft_mcp.schemas import (
    DefineRigInput,
    DefineRigResult,
    MotionExportKind,
    MotionsInput,
    MotionsResult,
    RenderMotionInput,
    RenderMotionResult,
)


@tool(
    "define_rig",
    DefineRigInput,
    title="Define Sprite Rig",
    result=DefineRigResult,
    destructive=False,
    tags={"animation"},
)
async def define_rig(params: DefineRigInput) -> ToolResult:
    """Name the movable parts of a drawn sprite so it can be animated without
    redrawing it.

    A rig is a list of boxes over ONE finished sprite — draw the character
    first, then carve it into head/torso/limb segments. Each part swings about
    its pivot (a joint, default top-center), and a part with a `parent` rides
    that parent: a shin hangs from its thigh, a forearm from its upper arm.
    render_motion then poses those parts to build every frame, so an
    8-frame walk costs one drawing instead of eight.

    Three things decide whether a rig works, and all show up in the preview:
    parts must together cover every drawn pixel (uncovered art is flagged
    magenta and silently disappears from rendered frames); joints (dots) must
    sit on the hip/shoulder/knee/elbow; and overlapping boxes must be ordered
    with `z` so a swinging limb never tears a hole — give the torso a box that
    runs over the hips and shoulders. Read guide topic='animation' first.

    Set source to a .pixelcraft project and omit rig_path to embed the rig.
    For loose PNG workflows pass an explicit rig_path ending in .json.

    Returns JSON {"rig", "source", "parts", "uncovered_pixels"}; plus the
    labelled preview image when preview=true. On failure returns "Error: ...".
    """
    embedded = params.rig_path is None
    if embedded:
        dest = project_path(params.source, must_exist=True)
        manifest, src = read_project(dest)
        src_p = dest
        exists = manifest.rig is not None
    else:
        assert params.rig_path is not None
        dest = resolve_rig(params.rig_path, must_exist=False)
        src_p, src, _ = load_canvas(params.source)
        exists = dest.exists()
    if exists and not params.overwrite:
        raise ValueError(f"A rig already exists at '{dest}'. Pass overwrite=true to replace it.")

    data: dict[str, Any] = {
        "source": str(src_p),
        "width": src.width,
        "height": src.height,
        "frame_width": params.frame_width,
        "frame_height": params.frame_height,
        "notes": params.notes,
        "parts": [p.model_dump(mode="json") for p in params.parts],
    }
    normalized = rig.normalize_rig(data, source_size=src.size)

    if embedded:
        write_project(dest, rig=normalized)
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(normalized, indent=2))

    fw, fh = rig.frame_size(normalized, src)
    payload: dict[str, Any] = {
        "rig": str(dest),
        "source": str(src_p),
        "frame_size": f"{fw}x{fh}",
        "parts": [
            f"{p['name']} {p['width']}x{p['height']} from ({p['x']},{p['y']}) z{p['z']}"
            + (
                f" -> ({p['at_x']},{p['at_y']})"
                if (p["at_x"], p["at_y"]) != (p["x"], p["y"])
                else ""
            )
            + (f" hangs from {p['parent']}" if "parent" in p else "")
            for p in sorted(normalized["parts"], key=lambda q: q["z"])
        ],
    }
    if not params.preview:
        return text_result(payload)

    scale = params.scale or auto_scale(src)
    image, uncovered = rig.rig_preview(src, normalized, scale)
    payload["uncovered_pixels"] = uncovered
    if uncovered:
        payload["warning"] = (
            f"{uncovered} drawn pixel(s) sit outside every part box (magenta in the "
            "preview) and will vanish from rendered frames. Widen a box or add a part."
        )
    return image_result(
        payload,
        json.dumps(payload, indent=2),
        Image(data=png_bytes(image), format="png"),
    )


@tool(
    "render_motion",
    RenderMotionInput,
    title="Render Motion Frames",
    result=RenderMotionResult,
    destructive=False,
    tags={"animation"},
)
async def render_motion(params: RenderMotionInput) -> ToolResult:
    """Generate a whole animation loop from one rigged sprite — the fast way
    to animate.

    Limbs swing about their joints and children follow their parents, so a
    stride flows instead of sliding. Every frame is made of art you actually
    drew: rotation is RotSprite (never a new color), offsets round to whole
    pixels, and walk/run lock the lowest pixel to the floor so feet stay
    planted and the body bob comes for free. Deterministic: the same rig
    renders byte-identical frames, and the loop closes seamlessly.

    Typical run: define_rig, then this with motion='walk' — pass export='gif'
    or export='spritesheet' to also write the final animation file in the same
    call. Start from a preset and adjust with `custom` rather than authoring
    channels from scratch.

    Pass project to render from its embedded rig and store frames with their
    timings in that same file. For a legacy rig_path and out_dir, write loose
    PNGs in order as '<prefix>_f00.png', ... instead.
    Returns JSON {"rig", "source", "motion", "frames", "out_dir",
    "frame_paths", "loop"} plus "exported"/"export_kind" when export is set;
    plus a filmstrip image when preview=true. On failure returns "Error: ...".
    """
    project = None
    if params.project is not None:
        if params.rig_path is not None or params.out_dir is not None or params.source is not None:
            raise ValueError("Provide project alone, or use legacy rig_path and out_dir.")
        project = project_path(params.project, must_exist=True)
        manifest, src = read_project(project)
        if manifest.rig is None:
            raise ValueError("Project has no rig. Call define_rig with the project as source.")
        if manifest.durations_ms and not params.overwrite:
            raise ValueError(
                "Project already has frames. Pass overwrite=true to replace the animation."
            )
        rig_data = manifest.rig
        rig_p = src_p = project
    else:
        if params.rig_path is None or params.out_dir is None:
            raise ValueError("Provide project or both legacy rig_path and out_dir.")
        rig_p = resolve_rig(params.rig_path, must_exist=True)
        rig_data = rig.load_rig(rig_p)
        source = params.source or rig_data.get("source")
        if not source:
            raise ValueError(
                f"rig '{rig_p}' records no source canvas. Pass source=<sprite.png> explicitly."
            )
        src_p, src, _ = load_canvas(source)
    rig_data = rig.normalize_rig(rig_data, source_size=src.size)

    motion = rig.resolve_motion(params.motion, params.custom)
    motion_parts, label = motion["parts"], motion["label"]
    count = params.frames or motion["frames"] or 8
    ground = motion["ground"] if params.ground_lock is None else params.ground_lock

    # Presets drive optional parts (shins, forearms) a simple rig lacks, so
    # only flag parts the caller named, or a preset that matched nothing.
    known = {p["name"] for p in rig_data["parts"]}
    named = params.custom or {}
    if isinstance(named.get("parts"), dict):
        named = named["parts"]
    missing = sorted({n for n in named if n != "*"} - known)
    driven = {n for n in motion_parts if n != "*"}
    if driven and not driven & known:
        missing = sorted(driven)

    frame_size = rig.frame_size(rig_data, src)
    if params.preview:
        filmstrip_layout(frame_size, count, params.columns, None)
    if params.export == MotionExportKind.GIF:
        check_gif_size(frame_size, count, params.export_scale, params.ping_pong)
    elif params.export == MotionExportKind.SPRITESHEET:
        spritesheet_layout(frame_size, count, params.sheet_columns, params.export_scale)

    out_dir = None
    paths = []
    if project is None:
        assert params.out_dir is not None
        out_dir = Path(params.out_dir).expanduser()
        check_output_path(out_dir)
        paths = [out_dir / f"{params.prefix}_f{i:02d}.png" for i in range(count)]
        if not params.overwrite and (clashes := [p.name for p in paths if p.exists()]):
            raise ValueError(
                f"{len(clashes)} frame file(s) already exist in '{out_dir}' "
                f"(e.g. {clashes[0]}). Pass overwrite=true, or use a different prefix."
            )
    else:
        check_frame_budget(frame_size, count)

    # Resolve export paths before writing frames, including invalid extensions.
    out_file = None
    if params.export is not None:
        suffix = ".gif" if params.export == MotionExportKind.GIF else ".png"
        target = params.export_path
        if target is None and out_dir is not None:
            target = str(out_dir / f"{params.prefix}{suffix}")
        tag = f"@{params.export_scale}x" if suffix == ".gif" else "_sheet"
        out_file = resolve_output(target, None, source=project, tag=tag, ext=suffix)

    images = rig.render_cycle(
        src, rig_data, motion_parts, count, ground=ground, lift=motion["lift"]
    )
    if project is not None:
        write_project(project, frames=images, durations_ms=[params.duration_ms] * len(images))
    else:
        assert out_dir is not None
        out_dir.mkdir(parents=True, exist_ok=True)
        for img, path in zip(images, paths, strict=True):
            img.save(path)

    exported: str | None = None
    export_kind: str | None = None
    if out_file is not None and params.export is not None:
        if params.export == MotionExportKind.GIF:
            write_gif(
                images,
                out_file,
                duration_ms=params.duration_ms,
                ping_pong=params.ping_pong,
                scale=params.export_scale,
            )
        else:
            write_spritesheet(
                images, out_file, columns=params.sheet_columns, scale=params.export_scale
            )
        exported, export_kind = str(out_file), params.export.value

    fw, fh = frame_size
    payload: dict[str, Any] = {
        "rig": str(rig_p),
        "source": str(src_p),
        "motion": label,
        "frames": count,
        "frame_size": f"{fw}x{fh}",
        "ground_lock": ground,
        "out_dir": str(out_dir) if out_dir is not None else None,
        "frame_paths": [str(p) for p in paths],
        "loop": loop_metrics(
            images, [p.name for p in paths] or [f"frame_{i:03d}" for i in range(count)]
        ),
        "next": (
            f"{export_kind} exported to {exported}; check loop.issues, then share the result"
            if exported is not None
            else "Use export_gif or export_spritesheet with the project path"
            if project is not None
            else "export_gif with these frame_paths (duration_ms 100-125 reads as walking "
            "speed), or pass export='gif' here to do it in one call"
        ),
    }
    if project is not None:
        payload["project"] = str(project)
    if exported is not None:
        payload["exported"] = exported
        payload["export_kind"] = export_kind
    if missing:
        payload["unused_motion_parts"] = (
            f"The motion drives {', '.join(missing)}, which this rig has no part for — "
            f"those channels did nothing. Rig parts: {', '.join(sorted(known))}."
        )
    if not params.preview:
        return text_result(payload)
    sheet, scale, _ = filmstrip(images, params.columns)
    payload["preview"] = f"{count} frames at {scale}x"
    return image_result(
        payload,
        json.dumps(payload, indent=2),
        Image(data=png_bytes(sheet), format="png"),
    )


@tool(
    "motions",
    MotionsInput,
    title="Built-in Motions",
    result=MotionsResult,
    read_only=True,
    destructive=False,
    tags={"animation", "reference"},
)
async def motions(params: MotionsInput) -> ToolResult:
    """Look up the built-in motion cycles instead of authoring keyframes by hand.

    Without a name: lists every motion with its frame count and what it reads
    as. With a name: returns the full channel data, ready to pass to
    render_motion as `custom` and edit. Returns JSON. On failure returns
    "Error: ...".
    """
    if params.name is None:
        return text_result(
            {
                "motions": [
                    {
                        "name": name,
                        "frames": data["frames"],
                        "notes": data["notes"],
                        "drives": sorted(k for k in data["parts"] if k != "*") or ["* (all parts)"],
                    }
                    for name, data in rig.MOTIONS.items()
                ],
                "part_names": list(rig.CONVENTIONAL_PARTS),
                "tip": "Name your rig parts as above and the presets just work. Fetch one by "
                "name to get its channels, then pass an edited copy as `custom`.",
            }
        )
    data = rig.MOTIONS.get(params.name.lower())
    if data is None:
        raise ValueError(
            f"unknown motion '{params.name}'. Available: {', '.join(rig.MOTION_NAMES)}."
        )
    return text_result({"name": params.name.lower(), **data})
