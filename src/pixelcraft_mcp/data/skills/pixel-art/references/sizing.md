# Canvas size

Pick from what the subject needs, then double it if the request says "detailed". Pixel art fails when the canvas is too big (empty, noisy) or too small (no room for shading).

| Size | Use | Budget |
| --- | --- | --- |
| 16x16 | icons, tiles, bullets | 1 ramp, 3-4 colors, no dithering |
| 24x24 | small items (fruit, coin, gem) | 1-2 ramps of 3-5 |
| 32x32 | props (chest, potion, skull) | 2-3 ramps of 5 |
| 48x48 | detailed single object, portrait | ramps of 5-7 plus dither accents |
| 48x64 | full character | heroic 1:3.5 head:body |
| 64x64 | character plus effects or mount | |
| 96x96 | character in an environment | |
| 128x96 | full scene with background layers | |

## Rules of thumb

- Head of a 64px-tall character: 14-18px. Eyes: 2x2 or 2x3 each.
- Leave a 1-2px transparent margin all around for the outline pass.
- "Highly detailed X" means 48x48 minimum, a 7-step ramp, and a selective outline.
- When in doubt, go smaller; crisp beats mushy.
