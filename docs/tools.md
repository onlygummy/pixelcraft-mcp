# Tools

This page lists the 50 registered tools grouped by purpose, explains how clients
discover them, and describes the conventions shared by all tools.

## Tool discovery

The server registers 50 tools. A client listing shows the 13 core workflow
tools (`guide`, `palettes`, `batch`, `render_sprite`, `inspect_canvas`, `lint`,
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

All 50 tools remain callable. Calling a hidden tool directly still works, but
FastMCP clients log a warning that the tool is not listed; calling it through
`call_tool` avoids the warning.

## Recommended sprite workflow

1. Use `render_sprite` to create a supported item as a transparent master PNG
   in a .pixelcraft project. For a custom design, start `batch` with `create_canvas`
   and point the batch at a new .pixelcraft path.
2. Use `inspect_canvas` for the preview and palette. Add pixel measurements
   or an ASCII region when you need exact coordinates.
3. Edit with `batch`, using `draw_shape` for geometric primitives. Use
   `finish_piece` or `export_png` when the true-size sprite is ready to export.

The individual drawing commands and the earlier `view_canvas`, `canvas_info`,
and `ascii_view` remain available for existing clients. New workflows can use
`draw_shape` and `inspect_canvas` as the shared entry points.

### Recipe Registry

Recipe data lives at the repository root in `recipes/<category>/<name>.json`.
The server fetches the public GitHub `main` commit, the index at that commit,
and only the definition requested. Registry files are not in the wheel.

| Tool | Purpose |
| --- | --- |
| `search_recipes` | With no category, list categories and counts. Pass `category` to discover styles; optionally filter by `style`, `query`, `tags`, and `limit` to find recipe IDs and compact metadata. |
| `get_recipe` | Retrieve the full reference, parameter definitions, pixel grid and palettes for `id`, optionally pinned to `revision`. |
| `render_sprite` | Pass `recipe_id`, `registry_revision`, and parameter choices to create a deterministic editable project or loose PNG. |

For example, discover `human`, find `human/female`, read its reference, then
render with the exact returned revision:

```json
{
  "params": {
    "recipe_id": "human/female",
    "registry_revision": "<revision returned by search_recipes>",
    "parameters": {"skin": "dark", "hair": "black", "outfit": "green"},
    "name": "hero",
    "preview": true
  }
}
```

Human variants are `chibi-pixel`, with a right-facing 16x32 three-quarter canvas; `classic-pixel` sword recipes have a 16x16
canvas and configurable material and lighting. Each ID denotes one file. Style is independent of category; new styles can use distinct names (e.g. `human/male-retro`) in the same category, and the index reports style counts. No external upload or publication endpoint is enabled.
`get_recipe` is useful as a reference even when designing an original sprite
with `batch` instead of rendering the template directly.

Registry-created projects store the ID, recipe version, pinned revision and
canonical parameter values. Reopen using `recipe_path` to reproduce the pinned
recipe (or provide replacement `parameters`). Use `search_recipes(refresh=true)`
to check for new entries; the cached index otherwise refreshes after one hour.
A cached pinned index and definition work offline. If the definition has never
been cached, the server needs GitHub access. Pass `revision` to `search_recipes` to inspect a pinned catalog. Set `PIXELCRAFT_RECIPE_CACHE` to
choose the local cache directory. For development, explicitly set
`PIXELCRAFT_RECIPE_DIR` to the checkout's `recipes/` directory; its revision
is a `local-` digest of the index and is not a GitHub commit.

To add a recipe, create one JSON file under its category, following the data
shape of the existing recipes. The renderer is declarative: grid rows, literal
hex palettes and validated parameter overrides only, with bounded dimensions
and no executable code. Run `uv run python scripts/build_recipe_index.py` to
regenerate `index.json` (metadata and SHA-256 per definition). CI validates the
index and refuses stale or invalid recipes. Commit the new file and index.

### Render a recipe

`render_sprite` version 1 renders a 16x16 diagonal sword. Choose a `straight`
or `broad` blade, `wood`, `iron`, or `gold` material, and lighting from
`top_left` or `bottom_right`. Material and light preserve the silhouette.
The PNG has a transparent background and a one-pixel margin.

```json
{
  "params": {
    "name": "gold sword",
    "recipe": {
      "version": 1,
      "template": "sword",
      "blade": "straight",
      "material": "gold",
      "light": "top_left"
    },
    "preview": true
  }
}
```

The example writes `gold_sword.pixelcraft` with the master and recipe embedded.
Return to that same path for inspection, edits, and export. Rerender deliberately
by setting `recipe_path` to a saved project or JSON recipe; use
`overwrite: true` to replace the master of an existing project. Opening or
inspecting a project uses the edited master and does not rerender it. An explicit
`path` ending in .png selects legacy loose PNG output.

## Project files and exports

A .pixelcraft project is a versioned ZIP containing the latest true-size master,
an optional recipe and rig, and one ordered animation with per-frame durations.
Tools never extract the archive to a work folder. Editing the master leaves the
stored frames intact; rerun `render_motion` with `overwrite: true` when you want
to replace that animation after editing. Drawing targets the master by default. Use a frame batch to edit an embedded frame.

| Task | Project workflow |
| --- | --- |
| Start custom work | `create_canvas(path="hero.pixelcraft", width=16, height=16)`, directly or as the first operation of a batch on that path. |
| Migrate loose files | `import_project` copies a master PNG and optionally a recipe JSON, rig JSON, and ordered frame PNGs. Source files stay available. |
| Rig and animate | `define_rig(source="hero.pixelcraft", parts=[...])` embeds the rig. `render_motion(project="hero.pixelcraft", motion="bob")` embeds frames without writing loose PNGs. |
| Import frames from a sheet | `slice_spritesheet(path="sheet.png", project="hero.pixelcraft", ...)` stores frames in the existing project. |
| Inspect | `inspect_canvas(path="hero.pixelcraft")` reports master pixels and project contents; add `frame_index` to inspect an embedded frame. `view_frames(project="hero.pixelcraft")` and `check_loop(project="hero.pixelcraft")` read the stored sequence. |
| Export | `export_png(path="hero.pixelcraft")` writes the master. `export_gif(project="hero.pixelcraft")` uses saved frame timings by default, and `export_spritesheet(project="hero.pixelcraft")` writes a grid PNG. |

Recreating a canvas with `create_canvas(overwrite=true)` starts with an empty
project and replaces its previous recipe, rig, and animation. Normal drawing
edits update the master and preserve project members.

`view_frames` accepts up to 64 frames, including when they are embedded.
Filmstrips, GIFs, and spritesheets have an output budget of 16,777,216 pixels
after scaling. Filmstrips count the full layout including gaps; GIFs count
every playback frame including ping-pong repeats. Reduce scale or frame count
when a request exceeds the limit.

### Edit an embedded frame

Frame indices start at zero. Inspect the selected frame with
`inspect_canvas(path="hero.pixelcraft", frame_index=3)`; the response includes
`frame_index` and `duration_ms`. To edit it, use the same path and index in
`batch`:

```json
{
  "params": {
    "path": "hero.pixelcraft",
    "frame_index": 3,
    "operations": [
      {"op": "shift_canvas", "params": {"dx": 0, "dy": -1}}
    ],
    "preview_diff": true
  }
}
```

Frame batches keep the frame dimensions and duration, and leave the master
and other frames intact. Use drawing and inspection operations here; creating
a canvas, resizing, editing another destination, and exporting are separate
operations. As in other drawing batches, earlier successful edits are kept
when a later operation fails and is reported in `failed`.

To align several frames, first review `plan_frame_alignment(project="hero.pixelcraft")`.
Then give `batch` the approved offsets and the exact `project_revision` returned
by the plan, instead of `operations`:

```json
{
  "params": {
    "path": "hero.pixelcraft",
    "project_revision": "<copy project_revision from the plan>",
    "frame_shifts": [
      {"frame_index": 1, "dx": 0, "dy": 2},
      {"frame_index": 3, "dx": -1, "dy": 1}
    ]
  }
}
```

The shifts save together in one project update. If the project changes after
planning, run `plan_frame_alignment` again before applying offsets. An invalid
index or a shift that would cut off visible pixels also leaves the project unchanged. Use
`allow_clipping: true` only to allow that loss deliberately. Inspect the
result with `check_loop(project=...)` before exporting the GIF.

Existing PNG-path, rig JSON, and frame-list calls continue to work. A project
currently stores one animation at a time. Export preview results are MCP
content; only explicit exports write standalone deliverables.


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
| `plan_frame_alignment` | Calculate integer `dx` and `dy` shifts to align frame ground or centers. Returns per-frame clipping counts. |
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
| `compare_canvas` | Compare equal-sized before/after PNGs; returns change bounds, added/removed/modified counts, and changes outside an optional expected region. |
| `view_canvas` | Render the canvas; `grid: true` adds labeled 8px coordinate gridlines |
| `canvas_info` | Dimensions and palette report without rendering |
| `export_png` | Nearest-neighbor upscaled PNG export; `name` builds `<name>@<scale>x.png`, or the source canvas derives the name |

### Calculate pixel geometry and verify edits

Pass `image: false` to `inspect_canvas` for text-only analysis. Each measurement
is opt-in. Coordinates are zero-based, and rectangles use `x`, `y`, `width`,
and `height`. Detail lists default to 12 entries and can be increased up to 64.
Counts are for the whole measurement.

| Option | Measurement |
| --- | --- |
| `components: true` | Alpha bounds, occupied pixel count, 4-connected component count, single-pixel count, and the largest component rectangles. |
| `sheet_regions: true` | Tight sprite rectangles split by fully transparent gutters, in recursive top-to-bottom then left-to-right order. Touching sprites or sprites without a full gutter may share a rectangle. |
| `edge_contrast: true` | Distinct opaque colors that touch horizontally or vertically, ordered by smallest luma gap, with contact counts and one example pixel pair per reported color pair. |
| `tile_seams: true` | Count of unequal pixel pairs on opposite edges. Offsets are row numbers for left/right and column numbers for top/bottom. A difference identifies a boundary to inspect for continuity. |
| `tile_preview: true` | Also measures seams and replaces the normal preview with an automatically scaled 3x3 repeat. `image: false` keeps the response text-only. |
| `symmetry_axis: "vertical"` or `"horizontal"` | Mirror comparison around the canvas midpoint, with visible pair counts and sample mismatches in `[x, y, mirrored_x, mirrored_y]` order. |

For components and sheet regions, `alpha_min` sets what counts as occupied
(default 1). Components describe connected pixels. Use gutter regions when a
sprite includes detached detail and neighboring sprites have transparent
separation. The analysis uses the same 1024x1024 canvas size limit as creation.

Use `plan_frame_alignment` with a `project` path or loose `frame_paths`, and
`anchor: "ground"` or
`"center"`. The first nonblank frame supplies missing targets. Ground aligns
the bottom occupied row and leaves X alone unless `target_x` is supplied.
Center aligns both axes, rounding to the upper or left pixel when needed.
The report returns `dx`, `dy`, and `clipped_pixels`. For embedded frames it
also returns a zero-based `frame_index` and leaves the project unchanged.
For loose frames, pass the offsets to `shift_canvas` after reviewing clipping. Blank frames have null offsets. The alpha threshold
controls the anchor, and the clipping count includes every nontransparent pixel.

Use `compare_canvas` with `before` and `after` PNG paths. An optional
`expected_region` lets you measure how many changes fall outside the intended
edit. `modified` includes visible color or partial alpha changes; RGB under
fully transparent pixels is ignored. Use `sample_limit: 0` for counts only.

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
