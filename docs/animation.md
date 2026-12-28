# Rig one drawing into a motion cycle

This page shows how to turn one drawn sprite into a looping animation with the
rigging tools.

## Before you start

- An MCP client connected to `pixelcraft-mcp`.
- A finished sprite saved as a PNG canvas.
- Read `guide` with `topic='animation'` before you rig.

## Steps

1. Draw the sprite. Put the limbs in a parts bin beside the sprite instead of
   on the body. `at_x` and `at_y` place a binned part on the body, and
   `frame_width` and `frame_height` keep the bin out of the frames.
2. Call `define_rig` to name the jointed parts. For each part, set a
   pivot and optionally a `parent`. The tool returns a labeled preview that
   shows joints and flags art no part covers.
3. Call `render_motion` with `motion='walk'` (or another motion). The result
   includes a `loop` report for the rendered frames. Pass `export='gif'` or
   `export='spritesheet'` to write the animation file in the same call;
   `duration_ms`, `ping_pong`, `export_scale`, and `sheet_columns` tune it.
   When the user has not chosen where files go, pass
   `out_dir=<work folder>/frames` and
   `export_path=<work folder>/<name>@<scale>x.gif` (or `_sheet.png`) so frames
   go in `frames/` and the animation file lands in the work folder root. If
   frames already live in `frames/`, pass `name` or `out_path` in the root to
   `export_gif` or `export_spritesheet`.
4. Check the loop. For hand-drawn frames, call `check_loop` with
   `frame_paths` in playback order; pass `preview: true` to add a filmstrip.
5. Call `export_gif` to write the looping GIF with per-frame durations when
   frames were not exported from `render_motion`. Ping-pong mode is available.

## What the parts mean

- **Pivot**: the joint a part rotates around. By default it is the top-center
  of the part's box.
- **Parent**: the part a child hangs from. A shin hangs from its thigh, and a
  forearm from its upper arm (forward kinematics). If a child's `at_x` and
  `at_y` are unset, its joint snaps onto the parent's bottom row.
- **Parts bin**: a rectangle of source pixels beside the sprite. Limbs drawn
  on top of each other cannot be boxed apart, so each limb gets its own
  rectangle.
- **Ground lock**: walk and run shift each frame so its lowest pixel sits on
  the rest pose's floor. Planted feet never sink or float, and body bob falls
  out of the leg angles.
- **RotSprite**: rotation upscales the part 8x with Scale2x and samples it back
  down at the new angle. Subpixel coverage keeps the most-covered pixels to
  preserve the part’s visible area where possible, while copying existing
  palette colors. The outline still follows the pixel grid as it turns.

## Motions and channels

`motions` lists the built-in cycles: walk, run, idle, bob, and
squash_land.

Motion channels:

- `angle`: degrees about the pivot; positive swings a hanging limb forward,
  toward +x.
- `dx`, `dy`
- `squash`
- `flip`
- `rot`: 90 degree steps.
- `visible`
- `use`: held; swaps in a separately drawn pose.

## Loop closure

Loops close under two rules:

- Layers that tile scroll exactly one tile period per loop.
- Sprites that do not tile start and end off-frame.

`render_motion` returns a `loop` report for the frames it rendered, and
`check_loop` measures any same-size PNG sequence in playback order, including
hand-drawn frames.

- `seam`: verdict for the wrap from the last frame back to frame 0. `clean`
  means the seam changes no more than the largest interior change; `jump`
  means it changes more; `duplicate` means the last frame matches frame 0;
  `static` means every frame is identical. Includes `changed_pixels`,
  `median_interior`, `max_interior`, and `note`.
- `transitions`: one entry per adjacent pair plus the seam, with
  `from_frame`, `to_frame`, `changed_pixels`, `changed_percent`,
  `ground_shift` (lowest opaque row change), and a `seam` flag on the wrap.
- `duplicate_frames`: adjacent pairs with zero changed pixels.
- `issues`: what to fix; on a clean seam, one entry saying `none` with the
  reason.

The verdict compares the seam against the loop's own interior changes, not a
fixed pixel count, so it fits both a 16px sprite and a 128px scene.

## Next steps

- See [Tools](tools.md) for every animation tool, and call `guide` with
  `topic='animation'` for craft guidance.
