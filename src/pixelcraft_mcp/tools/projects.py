"""Import a loose master PNG and its optional animation into one project."""

from __future__ import annotations

from pixelcraft_mcp import rig
from pixelcraft_mcp.app import tool
from pixelcraft_mcp.files import load_canvas, resolve_output, resolve_rig
from pixelcraft_mcp.preview import ToolResult, text_result
from pixelcraft_mcp.projects import PROJECT_SUFFIX, check_frame_budget, is_project, write_project
from pixelcraft_mcp.schemas import ImportProjectInput, ImportProjectResult
from pixelcraft_mcp.tools.recipes import load_sprite_recipe


@tool(
    "import_project",
    ImportProjectInput,
    title="Import Pixelcraft Project",
    result=ImportProjectResult,
    idempotent=False,
    tags={"canvas", "animation"},
)
async def import_project(params: ImportProjectInput) -> ToolResult:
    """Copy an existing PNG and optional rig and frames into one .pixelcraft file.

    Use this to migrate loose files. Frames stay in their input order, with
    explicit durations or 100 ms per frame by default. The source files are
    left in place; use the project path for subsequent edits and exports.
    """
    if is_project(params.source):
        raise ValueError("source must be an existing PNG. Use a project path directly to edit it.")
    source, img, _ = load_canvas(params.source)
    dest = resolve_output(params.path, params.name, source=source, tag="", ext=PROJECT_SUFFIX)
    if dest.exists() and not params.overwrite:
        raise ValueError(f"'{dest}' already exists. Pass overwrite=true to replace the project.")
    data = None
    if params.rig_path is not None:
        rig_file = resolve_rig(params.rig_path, must_exist=True)
        data = rig.normalize_rig(rig.load_rig(rig_file), source_size=img.size)
    frames = []
    for frame_path in params.frame_paths:
        _, frame, _ = load_canvas(frame_path)
        if frames and frame.size != frames[0].size:
            raise ValueError("All imported frames must have matching dimensions.")
        check_frame_budget(frame.size, len(params.frame_paths))
        frames.append(frame)
    recipe = (
        load_sprite_recipe(params.recipe_path).model_dump()
        if params.recipe_path is not None
        else None
    )
    durations = [100] * len(frames) if params.durations_ms is None else params.durations_ms
    write_project(
        dest,
        canvas=img,
        recipe=recipe,
        rig=data,
        frames=frames,
        durations_ms=durations,
        replace=True,
    )
    return text_result(
        {
            "project": str(dest),
            "width": img.width,
            "height": img.height,
            "has_rig": data is not None,
            "frames": len(frames),
        }
    )
