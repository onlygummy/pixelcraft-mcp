# Tools

This page lists the 42 tools grouped by purpose and the conventions shared by
all tools.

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
| `finish_piece` | Close a piece in one call: optional palette snap, outline, safe lint fix, SPAA, and PNG export |
| `lint` | Score a piece for near-duplicate colors, stray specks, color budget, and a half-finished outline; fix the safe ones |
| `style_report` | Measure style without changing the canvas: palette budget, near-duplicates, pure colors, luma ramp, value bands, hue shift, silhouette, outline coverage, dither share, tips |

## Drawing

| Tool | Purpose |
| --- | --- |
| `create_canvas` | New PNG up to 1024x1024, any background or transparent |
| `draw_pixels` | Batch-set pixels, with per-point colors |
| `draw_line`, `draw_rect`, `draw_ellipse` | Shape primitives, filled or outlined |
| `flood_fill` | Paint-bucket fill of a contiguous region |
| `replace_color` | Exact-match palette swap |
| `apply_palette` | Snap all colors to the nearest entry of a palette |
| `outline_sprite` | Auto 1px outline: solid, or selective darkened neighbor colors |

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
| `export_gif` | Looping GIF, per-frame durations, ping-pong |
| `export_spritesheet` | Pack frames into a grid PNG |
| `slice_spritesheet` | Split a sheet back into frame canvases |

## Inspection and export

| Tool | Purpose |
| --- | --- |
| `view_canvas` | Render the canvas; `grid: true` adds labeled 8px coordinate gridlines |
| `canvas_info` | Dimensions and palette report without rendering |
| `export_png` | Nearest-neighbor upscaled PNG export |

## Conventions

Mutating tools accept `preview: true` to return a rendered image in the same
call, and `preview_diff: true` to return only the region that changed (roughly
90% fewer image tokens while iterating; falls back to the full canvas when the
change is large). Colors are hex (`#1a1c2c`, `#1a1c2cff`), CSS names
(`crimson`), or `transparent`, which erases.

Mutating tools also include a compact `review` object in the result: the lint
score, color count, issues, and any ready-to-run `suggest` operation that fixes
them safely (for example `lint` with `fix: true` or `outline_sprite`). It saves
a separate `lint` call after each edit and is omitted for an empty canvas or
when `review: false` is passed. `batch` computes it once on the final canvas
and can start from a missing file when its first operation is `create_canvas`,
so a whole piece can be created, drawn, reviewed, finished, and exported in one
or two calls.

Every tool publishes an output schema. Data-returning tools have typed object
schemas: they put the payload in `structuredContent` matching that schema, and
keep the same JSON as text for models that read text. `guide` and `ascii_view`
are prose-only tools whose output schema is just FastMCP's wrapped `result`
string, with no typed fields. A failing call sets MCP `isError` and returns
text starting with `Error: `; `batch` instead reports per-operation failures in
its `failed` list.

Clients that support MCP Skills can discover the `pixel-art` skill, which
carries the workflow guide, one file per guide topic, and the palettes from the
same data as `guide` and `palettes`. The `guide` tool stays the always-available
interface for every client.
