---
name: pixel-art
description: Create, edit, inspect, and animate pixel art on local PNG canvases with pixelcraft-mcp tools for sprites, icons, tiles, characters, scenes, shading ramps, palettes, GIFs, and spritesheets. Use when the user asks to draw, fix, review, or export pixel art or game sprites. Do not use for photo editing or vector graphics.
---

# Pixel Art

## Overview

Pixelcraft keeps new artwork in a .pixelcraft project and exports PNG and GIF on request. This skill is the staged workflow and craft playbook for using its tools well. Follow the stages in order; after every stage call `inspect_canvas` and check the gate before moving on. The reference files carry the detailed recipes, and the `guide` tool serves the same text by topic.

Reference lookup: when this skill is loaded, read `references/<topic>.md`; when only the `guide` tool is available, call `guide(topic='<topic>')`. Both return the same text. Topic names are listed in the Reference map below.

## When to use this skill

- Creating a new pixel-art sprite, icon, tile, prop, character, or scene on a PNG canvas.
- Editing or finishing an existing canvas: shading, outlines, palette cleanup, SPAA, or export.
- Rigging a sprite and rendering, checking, or exporting an animation loop (GIF or spritesheet).

Do not use for photo editing, vector graphics, or non-pixel-art illustration.

## Prerequisites

- pixelcraft-mcp server connected. A few core tools are always listed: `guide`, `palettes`, `batch`, `render_sprite`, `inspect_canvas`, `lint`, `finish_piece`, `define_rig`, `render_motion`, `check_loop`, `export_png`, `export_gif`, and `export_spritesheet`. For any other tool (for example `draw_shape`, `shade_region`, or `create_canvas`), call `search_tools` with a short query to fetch its schema, then invoke it directly or through `call_tool`. Regular tools take their arguments under `params`; for a `batch` operation, search the drawing tool to get its exact `params`.
- Tools write real files. Pass paths with underscores and no spaces, or use the `name` shortcut. Absolute paths are safest because relative paths resolve from the server working directory.

## Workflow

For a supported item, find `search_recipes` via `search_tools`, list categories first, and use `get_recipe` for the selected reference. Pass its recipe ID and revision to `render_sprite` to create a project with an
embedded recipe. For a custom design, pass the desired .pixelcraft `path` to
`batch` and start with `create_canvas`. In either case, inspect with
`inspect_canvas`, edit with `batch` and `draw_shape`, and export only the
formats requested. Import existing assets with `import_project`.

### Stage 0: Size and plan

Pick the canvas size from the sizing reference (`references/sizing.md` or
`guide(topic='sizing')`). Decide one light direction and keep it through
every shading call. List the materials in the subject.

Use one .pixelcraft file per piece and underscores in file names. The project
contains the latest master canvas and optionally its recipe, rig, and frames.
`define_rig` accepts the project as `source`; omit `rig_path` to embed the rig.
`render_motion(project=...)` embeds the frames. Use the same project with
`view_frames`, `check_loop`, `export_gif`, and `export_spritesheet`.
Use `export_png` for the master. An explicit `export_path` or `out_path` takes
precedence over the default export names.

For an existing loose PNG workflow, keep using its master path, rig JSON,
and frame paths. Conventional names are `<name>_<width>x<height>.png` for a
loose master, `<name>@<scale>x.png` or `.gif` for exports, and `<name>_sheet.png`
for a spritesheet. Always follow the user's chosen paths.

### Stage 1: Palette first

Call `build_ramp` once per material (5 steps; 7 for the hero material). Or pick a curated set with `palettes`. Never invent colors ad hoc mid-drawing. See the color reference for ramps, budgets, and shared shadows.

### Stage 2: Silhouette

Draw the whole subject as ONE flat dark shape. Pick the cheapest tool for each part; describing a shape beats enumerating its pixels:

- angular masses (roofs, hulls, blades, mountains, wings): `draw_shape` with `shape="polygon"`
- organic contours (necks, torsos, tails, hair, flames): `draw_shape` with `shape="curve"`
- round masses: `draw_shape` with `shape="ellipse"`
- irregular detail you can sketch as text: `paint_grid`

Carve concavities back out with the same tools in `'transparent'`.

Gate: call `inspect_canvas`. Is the subject readable from shape alone? If not, fix now; nothing later can rescue a bad silhouette.

### Stage 3: Flat colors

Fill each material region with its ramp's base color (`flood_fill` on the silhouette, or `paint_grid` regions). No shading yet.

Gate: every region is a flat base color, about 16 colors max on the canvas.

### Stage 4: Shading

Call `shade_region` once per material with the same light every call: `form` for organic shapes (bodies, foliage, clouds, cloth), `sphere` for round things, `cylinder` for limbs, bottles, and trunks, and `bevel` for flat-faced things (armor, crates). Large smooth areas (sky, glow) use `draw_gradient` with `dither='bayer4'`. See the shading reference for the 60/25/15 rule, ambient occlusion, cast shadows, specular, and bounce light.

Gate: light reads from ONE direction; base color still covers about 60%.

### Stage 5: Details

Now (not earlier) add the face, patterns, texture, and seams with `paint_grid` or `draw_pixels`. Use the darkest ramp step in crevices and contacts (ambient occlusion). Use 1-2px brightest-step specular ONLY on shiny materials. Load the materials reference for surface recipes and the characters reference for faces and proportions.

### Stage 6: Finish

Default: call `finish_piece` once. It runs the closing steps in the safe order: optional palette snap, optional 1px outline (`outline_sprite`), lint fix, optional SPAA (`apply_spaa`), and optional PNG export. Use `outline='selective'` for a soft look or `outline='solid'` with a `#1a1c2c`-style color for game sprites; set `spaa=true` to soften diagonal staircases. Aim for a lint score of at least 90; if colors are over budget, call `apply_palette` with your ramps. Finish with `inspect_canvas` at a high scale.

Manual path when you need step-by-step control: `outline_sprite`, then `apply_spaa` (leave `interior=false` under about 32px), then `lint` with `fix=true`, then `export_png`.

### Token discipline

1. Batch each stage. Send a whole stage as ONE `batch` call instead of one call per operation; every separate call re-sends the conversation so far. Plan the stage, batch it, then view once.
2. Describe shapes, don't enumerate pixels. `draw_shape`, `draw_gradient`, `shade_region`, and `paint_grid` each replace tens to hundreds of single-pixel placements.
3. While iterating on one detail, pass `preview_diff=true` to get back only the changed region; it implies `preview=true`.
4. Every mutating result includes a compact `review` object (lint score, colors, issues, ready-to-run `suggest` ops). Set `review=false` to skip it on large canvases or rapid retries.

Symmetric subject? Draw the left half through stage 5, call `mirror_canvas`, then break symmetry (weapon, pose, lighting on one side).

## Gotchas

- File and directory names never contain spaces; use `_`. Masters are `<name>_<width>x<height>.png`, scaled exports are `<name>@<scale>x.png`, and `@` is reserved for scale factors.
- When the user has not chosen a file location, the default work folder keeps the master, exports, spritesheet, and rig JSON in the folder root and frames in `frames/` beside the master (or `<name>_frames/` when several pieces share a folder). Explicit user paths and folders always win.
- `batch` can start from a missing canvas only when `create_canvas` is its first operation. Omit `path` from operation params; the batch supplies the canvas path.
- `finish_piece` runs lint before SPAA so the soft edge blends are not merged away. Do not swap that order by hand.
- `lint` and `style_report` ignore semi-transparent SPAA blending pixels in palette checks. Do not treat partial alpha as extra palette colors.
- Every mutating tool accepts `preview=true` and `preview_diff=true`; `preview_diff=true` implies preview and shows only the changed region. Use them to check gates without opening files.
- A motion key at `t = 1` is an error; cycles wrap on their own, so keys stay in `[0, 1)`.

## Validation

1. After every workflow stage, call `inspect_canvas` and check that stage's gate.
2. After finishing, read `review` (or call `lint`) and target score 90 or higher with no near-duplicates, strays, or over-budget palette.
3. Use `style_report` to compare drafts and confirm hue shift, value bands, silhouette, outline coverage, and dither share without changing the file.
4. For animation, use the `loop` report from `render_motion` or call `check_loop` on hand-drawn frames; fix `jump` and `duplicate` seams before exporting.

## Reference map

| Topic | Skill file | Guide call | Load when |
| --- | --- | --- | --- |
| sizing | `references/sizing.md` | `guide(topic='sizing')` | Choosing canvas size and proportions |
| color | `references/color.md` | `guide(topic='color')` | Building ramps, color budget, harmonizing |
| shading | `references/shading.md` | `guide(topic='shading')` | `shade_region` modes, light, AO, cast shadows |
| dithering | `references/dithering.md` | `guide(topic='dithering')` | Gradients and textured areas |
| materials | `references/materials.md` | `guide(topic='materials')` | Metal, glass, wood, stone, cloth, foliage, fire, water, skin |
| characters | `references/characters.md` | `guide(topic='characters')` | Character proportions, silhouette, faces |
| scenes | `references/scenes.md` | `guide(topic='scenes')` | Layered scenes, backgrounds, scene light |
| animation | `references/animation.md` | `guide(topic='animation')` | Rigging, motion, GIF, spritesheet, loops |
| palettes | `references/palettes.md` | `palettes` | Curated palettes (generated from PALETTES) |

## Quick example

Use `render_sprite` with `name="gold sword"` and `recipe={"material":"gold"}` to render a 16x16 item. Inspect the master with `inspect_canvas` and keep the returned recipe to render another material later.

For a custom 16x16 sprite:

1. `batch` with `path` set to `my_hero.pixelcraft` and operations starting with `create_canvas` (`width=16`, `height=16`), then draw operations such as `draw_shape` with `shape="ellipse"` and `shade_region`.
2. `finish_piece` with the same path, `outline='selective'`, `lint_fix=true`, `spaa=true`, `export_name='my hero'`, and `export_scale=8`; it writes `my_hero@8x.png` beside the project and returns the review.
