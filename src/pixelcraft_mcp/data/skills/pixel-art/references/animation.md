# Animation

Do not draw frame by frame. Draw ONE sprite, rig it, and let the server pose the frames. An 8-frame walk should cost one drawing.

## The loop

1. Draw the character once, side-on, facing right, in a neutral pose with arms and legs hanging straight. Finish it properly (see `SKILL.md` workflow); every frame is made of these exact pixels, so flaws repeat 8 times.
2. Draw the limbs in a parts bin, not on the body. Make the canvas wider than the sprite and draw each limb segment out to the side, clear of the others: upper arm, forearm (plus hand), thigh, shin (plus foot), for the back and front side. Keep head and torso where they belong. Why: a part is a rectangle of source pixels, so limbs drawn on top of each other can never be boxed apart, but a side view needs them to overlap once placed.
3. Call `define_rig`. Name parts `head`, `torso`, `arm_back`, `arm_front`, `leg_back`, `leg_front` (the upper segments, given `at_x`/`at_y` on the body) and `forearm_back`, `forearm_front`, `shin_back`, `shin_front` with `parent=<the upper segment>` and no `at_x`/`at_y`; their joint snaps onto the parent's bottom row. Set `frame_width`/`frame_height` to the sprite so the bin never shows. Single-segment limbs work too: skip the lower parts.
4. Check the preview. Magenta = drawn pixels no box covers (they vanish). Dots = joints: each must sit on the hip, shoulder, knee, or elbow.
5. Call `render_motion` with `motion='walk'` or `'run'` to get frames plus a `loop` report. Pass `export='gif'` or `export='spritesheet'` to write the final animation file in the same call; `duration_ms`, `ping_pong`, `export_scale`, and `sheet_columns` tune it. Otherwise call `export_gif` on the returned `frame_paths` afterward. 100-125ms per frame reads as walking; 60-80ms as running. When the user has not chosen a location, pass `out_dir=<work folder>/frames` and `export_path=<work folder>/<name>@<scale>x.gif` (or `_sheet.png`) so frames go in `frames/` and the animation file lands in the work folder root; an omitted `export_path` defaults to `<out_dir>/<prefix>.gif` (or `.png`), inside `frames/`. If frames already live in `frames/`, pass `name` or `out_path` in the root to `export_gif` or `export_spritesheet`. When several pieces share one folder, use `<name>_frames/` instead of `frames/`.
6. Check the loop. `render_motion` returns a `loop` report; for hand-drawn frames call `check_loop` with `frame_paths` in playback order. A `jump` seam means the last frame changes more than any normal step back to frame 0; `duplicate` means the last frame equals frame 0.

## How limbs move

- Parts swing about their pivot with the `angle` channel (degrees; positive swings a hanging limb's end toward `+x`, forward). The pivot defaults to the top-center of the box, where a limb hangs from.
- Children ride their parent: rotate the thigh and the shin goes with it, then bends at the knee by its own angle. That is what makes a stride flow instead of sliding blocks.
- Rotation is RotSprite: the part is upscaled 8x with Scale2x, then rasterized by subpixel coverage to stabilize its visible area while reusing the drawn colors. Thin features can still change shape on the pixel grid; inspect the filmstrip when rotating narrow parts.
- Ground lock (on for walk and run): every frame is shifted so the lowest pixel sits on the rest pose's floor. Planted feet never sink or float, and the body's up-and-down bob falls out of the leg angles for free.

## Rigging rules

- Z-order: back limbs lowest, then torso, then front limbs, head highest. Shade the back limbs one ramp step darker; depth reads from value.
- Overlap the joints. The torso box should run 2-3px over the hips and shoulders, so a swinging limb never opens a hole at its root.
- Anchor `bottom` for legs and body, `center` for heads and floating props.

## Motion rules

- Keys are `[t, value]` with `t` in `[0, 1)`. The cycle wraps on its own; a key at `t=1` is an error, not a closing frame.
- `dx`/`dy`/`squash` round to whole pixels; amplitudes under about 2px on a 32px sprite quantize away. Angles do not round.
- Contrast beats smoothness. 8 punchy frames read better than 24 soft ones.
- Opposition sells weight: arms swing against legs.
- Start from a preset (`motions`) and override one part with `custom` rather than authoring a cycle from scratch.
- `flip`/`rot` (90-degree steps) and the `use` part-swap still exist for poses no rotation can reach, such as a hand opening or a face turning.

## Moving a whole scene

Rig the scrolling layers as parts and drive them with `'*'` or per-layer `dx` at different rates for parallax (turn ground lock off). For a background that repeats, `shift_canvas` with `wrap=true` is cheaper.
