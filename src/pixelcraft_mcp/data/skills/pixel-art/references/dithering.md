# Dithering

Blending two ramp steps with a pattern. Powerful, easy to overdo.

## Use for

Skies and large gradients (`bayer4`), soft round shading on areas larger than 20px (checker at the band boundary), glow falloff, water, fog, worn texture.

## Do not use on

Sprites under 32px, faces, focal details, clean armor. Noise destroys readability at small sizes.

## Patterns

- Via `draw_gradient` `dither` param: `checker` = coarse retro 50% mix; `bayer2` fine; `bayer4` smoothest, best for skies.
- By hand (`paint_grid`): alternate two adjacent ramp steps in a 1px checker along the boundary between their bands, 2-4px wide zone.
- Only ever dither adjacent ramp steps; never distant colors.
