"""Craft guides: the systematic method, served on demand by guide."""

from __future__ import annotations

GUIDES: dict[str, str] = {
    "workflow": """PIXEL ART WORKFLOW — follow these stages IN ORDER. Do not skip ahead.
After every stage call view_canvas and check the listed gate before continuing.

STAGE 0 — SIZE & PLAN.
  Pick canvas size from the sizing guide (guide topic='sizing').
  Decide ONE light direction now (default 'top_left') and write it in your plan.
  List the 2-4 materials in the subject (skin, metal, cloth, glass...).
  Name files with underscores, never spaces: master canvas
  '<name>_<width>x<height>.png', scaled export '<name>@<scale>x.png'.
  Pass name= to create_canvas, finish_piece, and the export tools to build
  those names from a friendly base name automatically.

STAGE 1 — PALETTE FIRST.
  One build_ramp call per material (5 steps; 7 for the hero material).
  Or pick a curated set: palettes. Never invent colors ad hoc mid-drawing.

STAGE 2 — SILHOUETTE.
  Draw the whole subject as ONE flat dark shape. Pick the cheapest tool for
  each part — describing a shape beats enumerating its pixels:
    angular masses (roofs, hulls, blades, mountains, wings)  draw_polygon
    organic contours (necks, torsos, tails, hair, flames)    draw_curve
    round masses                                             draw_ellipse
    irregular detail you can sketch as text                  paint_grid
  Carve concavities back out with the same tools in 'transparent'.
  GATE: view the canvas — is the subject readable from shape alone? If not,
  fix NOW; nothing later can rescue a bad silhouette.

STAGE 3 — FLAT COLORS.
  Fill each material region with its ramp's base color (flood_fill on
  the silhouette, or paint_grid regions). No shading yet.
  GATE: every region is a flat base color, ~16 colors max on canvas.

STAGE 4 — SHADING.
  One shade_region call per material (same light every call!):
  form = organic shapes (bodies, foliage, clouds, cloth), sphere = round things,
  cylinder = limbs/bottles/trunks, bevel = flat-faced things (armor, crates).
  Large smooth areas (sky, glow): draw_gradient with dither='bayer4'.
  GATE: light reads from ONE direction; base color still covers ~60%.

STAGE 5 — DETAILS.
  Now (not earlier) add: face, patterns, texture, seams — with paint_grid
  or draw_pixels. Darkest ramp step in crevices/contacts (ambient
  occlusion). 1-2px brightest-step specular ONLY on shiny materials.

STAGE 6 — FINISH.
  outline_sprite (mode='selective' for soft look, 'solid' #1a1c2c-style
  for game sprites). Then apply_spaa — it softens diagonal staircases
  and is what makes edges read as drawn rather than blocky (leave
  interior=false under ~32px). Then lint fix=true: it merges colors
  nobody can tell apart and cleans stray specks. Aim for score >= 90; if it
  reports colors over budget, apply_palette with your ramps. Final
  view_canvas at high scale.

TOKEN DISCIPLINE — two rules, both worth more than they look.
  1. BATCH EACH STAGE. Send a whole stage as ONE batch call rather than
     one call per operation: every separate call re-sends the conversation so
     far, so 25 calls cost far more than 25 operations inside 4 calls. Plan the
     stage, batch it, then view once.
  2. DESCRIBE SHAPES, DON'T ENUMERATE PIXELS. polygon/curve/gradient/shade/
     paint_grid each replace tens to hundreds of single-pixel placements.
  While iterating on one detail, pass preview_diff=true to get back just the
  changed region instead of the whole canvas.

Symmetric subject? Draw the left half through stage 5, mirror_canvas,
then break symmetry (weapon, pose, lighting on one side).""",
    "sizing": """CANVAS SIZE — pick from what the subject needs, then double it if the
request says 'detailed'. Pixel art fails when the canvas is too big (empty,
noisy) OR too small (no room for shading). Sweet spots:

  16x16   icons, tiles, bullets            1 ramp, 3-4 colors, no dithering
  24x24   small items (fruit, coin, gem)   1-2 ramps of 3-5
  32x32   props (chest, potion, skull)     2-3 ramps of 5
  48x48   detailed single object 'portrait' ramps of 5-7 + dither accents
  48x64   full character, heroic 1:3.5 head:body
  64x64   character + effects / mount
  96x96   character IN an environment
  128x96  full scene with background layers

Rules of thumb:
  - Head of a 64px-tall character: 14-18px. Eyes: 2x2 or 2x3 each.
  - Leave 1-2px transparent margin all around for the outline pass.
  - 'Highly detailed X' => 48x48 minimum + 7-step ramp + selective outline.
  - When in doubt go SMALLER; crisp beats mushy.""",
    "color": """COLOR — palette discipline is what makes art look professional.

  1. RAMPS, NOT COLORS. Materials get a 5-step ramp (build_ramp), not one
     color. The tool hue-shifts for you: shadows toward blue, highlights toward
     warm — never shade by adding black/white; that makes mud.
  2. BUDGET: <=4 ramps per sprite. Merge: leather+wood+hair can share one brown
     ramp. Whole sprite <=16 colors (32 for big scenes). Check canvas_info.
  3. SHARED SHADOWS: reuse ONE very dark color (e.g. #1a1c2c) as the darkest
     step of every ramp — instantly unifies the piece. Replace each ramp's
     darkest with it via replace_color at the end if needed.
  4. SATURATION peaks in midtones; highlights are pale, shadows are deep but
     never pure black (except a deliberate outline style).
  5. HERO CONTRAST: the focal point gets the most saturated color and the
     biggest value jump; background colors are desaturated and lighter.
  6. Curated 16-color sets in palettes when speed matters more than a
     custom look; apply_palette snaps stray colors afterward.
  7. MEASURE, DON'T GUESS: style_report reports palette budget, ramp luma
     gaps, warm/cool hue shift, value-band shares, silhouette, outline and
     dither numbers without touching the file; use it beside lint to compare
     drafts and confirm a finish pass.""",
    "shading": """SHADING — form comes from VALUE placed with intent.

  ONE LIGHT SOURCE. Decide direction before shading anything; every
  shade_region call uses the same 'light'. Mixed lights = broken form.

  60/25/15 RULE: base color ~60% of a region, shadow ~25%, highlight ~15%.
  If shading covers most of a region, undo — you have pillow-shading.

  WHICH MODE (shade_region):
    form      ANY organic silhouette — creature bodies, foliage clumps, clouds,
              cloth, rocks. Each lobe rounds on its own; the default choice.
    sphere    fruit, heads, orbs — one round mass
    cylinder  limbs, bottles, trunks, towers, barrels(on side)
    bevel     flat-faced things: armor plates, crates, stone blocks, UI
  form/sphere/cylinder keep the 60/25/15 proportions for you, so every object
  in a piece shades in the same style. Ramp is auto-built from the region
  color (which stays the base); pass your own for a custom look.

  BY HAND ON TOP (paint_grid / draw_pixels):
    - Ambient occlusion: darkest step where things touch (under chin, arm
      against torso, object on ground). 1px lines, biggest impact per pixel.
    - Cast shadow: flat 1-2 step-darker shape on the surface BELOW, offset
      away from the light. Ground shadow = dark ellipse under feet.
    - Specular: 1-2px of the ramp's brightest step, only on wet/metal/glass.
    - Bounce light: 1px of a slightly lighter cool step on the shadow-side
      rim makes objects feel 3D (skip on matte cloth).

  BIG SMOOTH AREAS: draw_gradient with your ramp + dither='bayer4'
  (sky, glow falloff, underwater). Never leave hard bands on areas > ~20px.""",
    "dithering": """DITHERING — blending two ramp steps with a pattern. Powerful, easy to overdo.

  USE for: skies and large gradients (bayer4), soft round shading on areas
  >20px (checker at the band boundary), glow falloff, water, fog, worn texture.
  DON'T on: sprites under 32px, faces, focal details, clean armor — noise
  destroys readability at small sizes.

  Via draw_gradient dither param: 'checker' = coarse retro 50% mix;
  'bayer2' fine; 'bayer4' = smoothest, best for skies.
  By hand (paint_grid): alternate two adjacent ramp steps in a 1px
  checker along the boundary between their bands, 2-4px wide zone.
  Only ever dither ADJACENT ramp steps — never distant colors.""",
    "materials": """MATERIALS — what sells each surface (apply after flat colors):

  METAL   High contrast: use 7-step ramp, skip steps between bands (hard
          transitions). Vertical/diagonal specular STREAKS of the brightest
          step, 1-2px wide. Shadows go cool. Edges/rivets: 1px bright top-left,
          1px dark bottom-right (bevel does this). Gold: warm browns + a near-
          white glint; silver: blue-grays.
  GLASS   The background must SHOW THROUGH: fill with a pale tint of what's
          behind (or leave part transparent). 1px darker rim at the edges.
          One long bright vertical streak near the lit edge + a short parallel
          one. Contents (liquid) get their own mini-ramp + an ellipse surface
          line 1 step lighter. A few isolated pure-white sparkle pixels.
  WOOD    Medium contrast brown ramp; grain = 1px wavy lines of adjacent
          steps ALONG the form (cylinder shade first, grain follows shading).
          Knots: 2-3px darker ellipses. Planks: 1px darkest seams.
  STONE   Gray-brown ramp, bevel shading, cracks = 1px dark zigzags; a few
          single lighter pixels for grit; moss = desaturated green clusters.
  CLOTH   Low contrast, soft: shade folds with bevel light bands following
          drape direction; no specular.
  FOLIAGE Draw leaf CLUSTERS (blobby masses), never single leaves. Sphere-
          shade each cluster; darkest color fills gaps between clusters;
          scatter a few single bright pixels on lit clusters only.
  FIRE    Ramp white->yellow->orange->deep red, radial gradient, NO outline,
          NO black; flame tips flick with 1px teardrops. Glow: radial gradient
          of the light's color into the surroundings, dithered at its edge.
  WATER   Horizontal bands of a blue ramp, 1px white sparkle line where light
          hits; reflections = vertical 1px streaks of the object's colors,
          broken every 2-3px.
  SKIN    3-4 step ramp, warm; shadows toward red/purple never green; blush =
          midtone+1 on cheeks; keep faces LOW detail at small sizes.""",
    "characters": """CHARACTERS — order of operations matters more than talent.

  1. PROPORTIONS by canvas height (heroic): head 1/3.5, shoulders 2 heads
     wide, hands at mid-thigh. Chibi/cute: head 1/2. Pick one, stay with it.
  2. SILHOUETTE FIRST as one dark shape. The pose must read with zero interior
     detail: gaps between arm and body, asymmetric stance, oversized signature
     props (sword, shield) — exaggerate; timid poses vanish at pixel scale.
  3. SYMMETRY: front-facing? Draw the LEFT half, mirror_canvas
     ('left_to_right'), then break symmetry with the weapon/props/lighting.
  4. FLATS: 3-4 material groups max (skin / armor / cloth / leather). Big
     readable shapes beat costume accuracy.
  5. SHADE: cylinder for limbs/torso, sphere for head, bevel for armor.
     Same light everywhere. Then AO: darkest step where limbs meet body,
     under the chin, under the belt.
  6. FACE at <=64px: eyes = 2px dark + 1px white catch-light, brow line,
     NO mouth or a 1px shadow. Do not model the nose.
  7. FINISH: selective outline; ground shadow ellipse so they don't float.
  Named characters: get the 2-3 iconic features right (mask eyes, chest
  emblem, color split) and simplify everything else aggressively.""",
    "scenes": """SCENES — a scene is 3 flat layers plus consistent light, not a photo.

  1. LAYERS: background (sky/far), midground (subject), foreground (frame
     elements). Draw back to front. Background: lighter, desaturated, LESS
     contrast (aerial perspective); foreground: darkest, most saturated.
  2. SKY: draw_gradient, 3-5 ramp colors, vertical, dither='bayer4'.
     Sunset: use palettes 'slso8' as-is.
  3. SUN/KEY LIGHT: declare position; it tints EVERYTHING's highlight ramp
     warm (raise hue_shift_deg to ~25 when building ramps for a sunny scene);
     shadows share one cool color. Cast shadows all point the same way,
     opposite the sun, hugging the ground plane.
  4. The subject gets the scene's strongest value contrast + sharpest outline;
     background objects get NO outline and 2-3 colors each.
  5. GROUND: horizontal texture bands getting sparser with distance; anchor
     every standing object with a contact shadow.
  6. Readability check: view_canvas — squint; if the subject doesn't pop
     instantly, darken the background or brighten the subject's rim.""",
    "animation": """ANIMATION — do NOT draw frame by frame. Draw ONE sprite, rig it,
and let the server pose the frames. An 8-frame walk should cost one drawing.

THE LOOP:
  1. Draw the character once, side-on, facing RIGHT, in a neutral pose with
     arms and legs hanging straight. Finish it properly (topic='workflow') —
     every frame is made of these exact pixels, so flaws repeat 8 times.
  2. DRAW THE LIMBS IN A PARTS BIN, not on the body. Make the canvas wider
     than the sprite and draw each limb segment out to the side, clear of the
     others: upper arm, forearm (+hand), thigh, shin (+foot), for the back
     and front side. Keep head and torso where they belong.
     Why: a part is a RECTANGLE of source pixels, so limbs drawn on top of
     each other can never be boxed apart — but a side view needs them to
     overlap once placed.
  3. define_rig. Name parts head, torso, arm_back, arm_front, leg_back,
     leg_front (the upper segments, given at_x/at_y on the body) and
     forearm_back, forearm_front, shin_back, shin_front with
     parent=<the upper segment> and NO at_x/at_y — their joint snaps onto
     the parent's bottom row. Set frame_width/frame_height to the sprite so
     the bin never shows. Single-segment limbs work too: skip the lower parts.
  4. Check the preview. Magenta = drawn pixels no box covers (they vanish).
     Dots = joints: each must sit on the hip/shoulder/knee/elbow.
  5. render_motion motion='walk' (or 'run') -> frames.
  6. export_gif on the returned frame_paths. 100-125ms per frame reads
     as walking; 60-80ms as running. render_motion returns a `loop` report;
     for hand-drawn frames call check_loop: a 'jump' seam means the last frame
     changes more than any normal step back to frame 0, 'duplicate' means the
     last frame equals frame 0.

HOW LIMBS MOVE:
  - Parts SWING about their pivot with the 'angle' channel (degrees; positive
    swings a hanging limb's end toward +x, i.e. forward). The pivot defaults
    to the top-center of the box — where a limb hangs from.
  - Children ride their parent: rotate the thigh and the shin goes with it,
    then bends at the knee by its own angle. That is what makes a stride
    flow instead of sliding blocks.
  - Rotation is RotSprite: the part is upscaled 8x with Scale2x and sampled
    back at the new angle, so it only ever reuses your drawn colors and edges
    stay clean. Thin (1px) features can still nick at odd angles — draw limbs
    at least 3px wide.
  - GROUND LOCK (on for walk/run): every frame is shifted so the lowest pixel
    sits on the rest pose's floor. Planted feet never sink or float, and the
    body's up-and-down bob falls out of the leg angles for free.

RIGGING RULES:
  - Z-ORDER: back limbs lowest, then torso, then front limbs, head highest.
    Shade the back limbs one ramp step darker — depth reads from value.
  - OVERLAP THE JOINTS. The torso box should run 2-3px over the hips and
    shoulders, so a swinging limb never opens a hole at its root.
  - ANCHOR 'bottom' for legs and body, 'center' for heads and floating props.

MOTION RULES:
  - Keys are [t, value] with t in [0, 1). The cycle wraps on its own; a key at
    t=1 is an error, not a closing frame.
  - dx/dy/squash round to whole pixels; amplitudes under ~2px on a 32px
    sprite quantize away. Angles do not round.
  - CONTRAST BEATS SMOOTHNESS. 8 punchy frames read better than 24 soft ones.
  - Opposition sells weight: arms swing against legs.
  - Start from a preset (motions) and override one part with `custom`
    rather than authoring a cycle from scratch.
  - flip/rot (90-degree steps) and the 'use' part-swap still exist for poses
    no rotation can reach — a hand opening, a face turning.

MOVING A WHOLE SCENE: rig the scrolling layers as parts and drive them with
'*' or per-layer dx at different rates — parallax for free (ground_lock off).
For a background that repeats, shift_canvas with wrap=true is cheaper.""",
}

GUIDE_TOPICS = list(GUIDES.keys())
