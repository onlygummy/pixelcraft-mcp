# Shading

Form comes from value placed with intent.

## One light source

Decide direction before shading anything; every `shade_region` call uses the same `light`. Mixed lights break form.

## 60/25/15 rule

Base color covers about 60% of a region, shadow about 25%, highlight about 15%. If shading covers most of a region, undo; that is pillow-shading.

## Which mode (`shade_region`)

- `form`: any organic silhouette: creature bodies, foliage clumps, clouds, cloth, rocks. Each lobe rounds on its own; the default choice.
- `sphere`: fruit, heads, orbs; one round mass.
- `cylinder`: limbs, bottles, trunks, towers, barrels on their side.
- `bevel`: flat-faced things: armor plates, crates, stone blocks, UI.

`form`, `sphere`, and `cylinder` keep the 60/25/15 proportions for you, so every object in a piece shades in the same style. The ramp is auto-built from the region color (which stays the base); pass your own for a custom look.

## By hand on top (`paint_grid` or `draw_pixels`)

- Ambient occlusion: darkest step where things touch (under the chin, arm against torso, object on ground). 1px lines, biggest impact per pixel.
- Cast shadow: flat 1-2 step-darker shape on the surface below, offset away from the light. Ground shadow = dark ellipse under feet.
- Specular: 1-2px of the ramp's brightest step, only on wet, metal, or glass.
- Bounce light: 1px of a slightly lighter cool step on the shadow-side rim makes objects feel 3D; skip on matte cloth.

## Big smooth areas

`draw_gradient` with your ramp and `dither='bayer4'` for sky, glow falloff, underwater. Never leave hard bands on areas larger than about 20px.
