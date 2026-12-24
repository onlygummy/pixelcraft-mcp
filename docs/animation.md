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
3. Call `render_motion` with `motion='walk'` (or another motion).
4. Call `export_gif` to write the looping GIF with per-frame durations.
   Ping-pong mode is available.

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
  down at the new angle, so a rotated limb reuses only the drawn palette and
  keeps a clean edge.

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

## Next steps

- See [Tools](tools.md) for every animation tool, and call `guide` with
  `topic='animation'` for craft guidance.
