# Tools

This page lists the 44 registered tools grouped by purpose, explains how clients
discover them, and describes the conventions shared by all tools.

## Tool discovery

The server registers 44 tools. A client listing shows the 13 core workflow
tools (`guide`, `palettes`, `batch`, `view_canvas`, `canvas_info`, `lint`,
`finish_piece`, `define_rig`, `render_motion`, `check_loop`, `export_png`,
`export_gif`, `export_spritesheet`) plus `search_tools` and `call_tool`, for
15 visible tools. Hidden tool schemas cost tokens only when searched.

`search_tools` takes a top-level `query` argument, for example
`{"query": "draw a rectangle"}`, and returns Markdown schemas for up to 5
hidden tools that match.

`call_tool` takes top-level `name` and `arguments` to run a hidden tool. For a
regular tool, put its parameters under `params` inside `arguments`:

```json
{
  "name": "create_canvas",
  "arguments": {"params": {"path": "gem_16x16.png", "width": 16, "height": 16}}
}
```

All 44 tools remain callable. Calling a hidden tool directly still works, but
FastMCP clients log a warning that the tool is not listed; calling it through
`call_tool` avoids the warning.

## Craft (color, shading, knowledge)

| Tool | Purpose |
| --- | --- |
| `guide` | Technique guide with topics: workflow, sizing, color, shading, dithering, materials, characters, scenes, animation |
| `build_ramp` | Build a dark-to-light ramp from one base color, with hue-shifted shadows and highlights |
| `shade_region` | Shade flat regions into 3D form in one call: form, sphere, cylinder_upright, cylinder_side, bevel |
| `draw_gradient` | Linear or radial gradients with ordered dithering (bayer4 or checker); target one flat color or fade out with transparent |
| `paint_grid` | Draw from a text grid and a character-to-color legend |
| `ascii_view` | Read the canvas back as a labeled character grid with coordinates |
| `mirror_canvas` | Draw half a symmetric subject, then mirror across an axis |
| `palettes` | Curated palettes: sweetie16, pico8, dawnbringer16, slso8, nes |
| `draw_polygon` | Angular silhouettes from vertices: hulls, roofs, blades, mountains |
| `draw_curve` | Quadratic or cubic Bezier strokes: necks, tails, hair, flames |
| `apply_spaa` | Sub-pixel anti-aliasing; partial alpha on transparent backgrounds |
| `batch` | Many operations on one canvas in one call, from `create_canvas` through drawing and `export_png`; the default way to draw |
| `finish_piece` | Close a piece in one call: optional palette snap, outline, safe lint fix, SPAA, and PNG export; `export_name` builds `<name>@<export_scale>x.png` |
| `lint` | Score a piece for near-duplicate colors, stray specks, color budget, and a half-finished outline; fix the safe ones |
| `style_report` | Measure style without changing the canvas: palette budget, near-duplicates, pure colors, luma ramp, value bands, hue shift, silhouette, outline coverage, dither share, tips |

## Drawing

| Tool | Purpose |
| --- | --- |
| `create_canvas` | New PNG up to 1024x1024, any background or transparent; `name` builds `<name>_<width>x<height>.png` |
| `draw_shape` | One entry point for line, rectangle, ellipse, polygon, and Bézier curve. Also accepted as a `batch` operation. |
| `draw_pixels` | Batch-set pixels, with per-point colors |
| `draw_line`, `draw_rect`, `draw_ellipse` | Shape primitives, filled or outlined |
| `flood_fill` | Paint-bucket fill of a contiguous region |
| `replace_color` | Exact-match palette swap |
| `apply_palette` | Snap all colors to the nearest entry of a palette |
| `outline_sprite` | Auto 1px outline: solid, or selective darkened neighbor colors |

Use `draw_shape` with the same geometry parameters as the individual drawing
tools and a `shape` value of `line`, `rect`, `ellipse`, `polygon`, or `curve`.
For a direct call, include the canvas `path` under `params`. In `batch`, the
operation inherits the batch path:

```json
{
  "op": "draw_shape",
  "params": {"shape": "ellipse", "x": 4, "y": 4, "width": 8, "height": 8, "color": "crimson"}
}
```

## Canvas surgery

| Tool | Purpose |
| --- | --- |
| `copy_region` | Copy or composite a rect within or between canvases, over or replace |
| `shift_canvas` | Shift by dx, dy, optionally wrapping |
| `resize_canvas` | Grow or crop bounds with a 9-way anchor, art unscaled |
| `scale_canvas` | Nearest-neighbor rescale |
| `transform_canvas` | Flip or rotate the whole canvas |

## Animation

| Tool | Purpose |
| --- | --- |
| `define_rig` | Name the jointed parts of a drawn sprite; a labeled preview flags art no part covers |
| `render_motion` | Generate a whole loop from one rigged sprite; returns a `loop` report for the rendered frames and can write the GIF or spritesheet in the same call |
| `motions` | Built-in cycles: walk, run, idle, bob, squash_land |
| `duplicate_canvas` | Start the next frame from the current one |
| `onion_view` | Current frame over faded ghosts of up to 3 earlier frames |
| `view_frames` | Filmstrip contact sheet |
| `check_loop` | Measure a frame loop: per-frame changed pixels, ground shift, and a seam verdict (clean, jump, duplicate, static); optional filmstrip |
| `export_gif` | Looping GIF, per-frame durations, ping-pong; `name` builds `<name>@<scale>x.gif`, or the first frame derives the name |
| `export_spritesheet` | Pack frames into a grid PNG; `name` builds `<name>_sheet.png`, or the first frame derives the name |
| `slice_spritesheet` | Split a sheet back into frame canvases |

## Inspection and export

| Tool | Purpose |
| --- | --- |
| `inspect_canvas` | Dimensions and palette plus a PNG preview by default. Set `image: false` for text only and supply `ascii_region` for a coordinate-labeled character grid. |
| `view_canvas` | Render the canvas; `grid: true` adds labeled 8px coordinate gridlines |
| `canvas_info` | Dimensions and palette report without rendering |
| `export_png` | Nearest-neighbor upscaled PNG export; `name` builds `<name>@<scale>x.png`, or the source canvas derives the name |

## Conventions

Mutating tools accept `preview: true` to return a rendered image in the same
call. `preview_diff: true` implies `preview: true` and returns only the changed
region (roughly 90% fewer image tokens; falls back when the change is large).
Colors are hex (`#1a1c2c`, `#1a1c2cff`), CSS names (`crimson`), or `transparent` to erase.

File and directory names cannot contain spaces; use `_` instead. Name a master
`<name>_<width>x<height>.png` (for example `test_gem_16x16.png`) and a scaled
export `<name>@<scale>x.png` (for example `test_gem@8x.png`). Tools reject
whitespace in the file name and in new parent directories the call would create,
with an `Error: ` explaining the rule; existing ancestors are left alone. When
the user has not chosen where files go, the default work folder keeps the
master, scaled exports, spritesheet, and rig JSON in the root and frame PNGs in
`frames/` beside the master (or `<name>_frames/` when pieces share a folder);
explicit user paths and folders win. See [Design](design.md#work-folder-layout).

`create_canvas`, `export_png`, `export_gif`, `export_spritesheet`, and
`finish_piece` can build the filename from a friendly base name: pass `name`
(`export_name` on `finish_piece`) and spaces become `_` before the tag is
appended. `create_canvas` adds `_<width>x<height>` (`my hero` at 32x32 gives
`my_hero_32x32.png`), `export_png` and `export_gif` add `@<scale>x`,
`finish_piece` adds `@<export_scale>x`, and `export_spritesheet` adds `_sheet`
(`my_hero_sheet.png`). Pass either a path or a name, not both; a name without
a folder lands next to the source canvas or first frame. With neither, exports
derive the name from the source canvas or first frame.

Mutating tools also include a compact `review` object in the result: the lint
score, color count, issues, and any ready-to-run `suggest` operation that fixes
them safely (for example `lint` with `fix: true` or `outline_sprite`). It saves
a separate `lint` call after each edit and is omitted for an empty canvas or
when `review: false` is passed. `batch` and `finish_piece` keep the working
canvas in memory for the whole call and compute one final review, not one per
operation. `batch` can start from a missing file when its first operation is
`create_canvas`, so a whole piece can be created, drawn, reviewed, finished,
and exported in one or two calls.

Every tool publishes an output schema. Data-returning tools have typed object
schemas: they put the payload in `structuredContent` matching that schema, and
keep the same JSON as text for models that read text. `guide` and `ascii_view`
are prose-only tools whose output schema is just FastMCP's wrapped `result`
string, with no typed fields. A failing call sets MCP `isError` and returns
text starting with `Error: `; `batch` instead reports per-operation failures in
its `failed` list.

Clients that support MCP Skills can discover the `pixel-art` skill, which
serves the workflow guide as `SKILL.md`, each guide topic as
`references/<topic>.md`, and the palettes as `references/palettes.md`. The
topic files are the Markdown that `guide` reads too, and `references/palettes.md`
is generated from the `palettes` data. The `guide` tool stays the
always-available interface for every client.
