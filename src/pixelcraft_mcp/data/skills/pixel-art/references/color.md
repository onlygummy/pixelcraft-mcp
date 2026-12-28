# Color

Palette discipline is what makes art look professional.

1. Ramps, not colors. Materials get a 5-step ramp with `build_ramp`, not one color. The tool hue-shifts for you: shadows toward blue, highlights toward warm. Never shade by adding black or white; that makes mud.
2. Budget: at most 4 ramps per sprite. Merge where you can: leather, wood, and hair can share one brown ramp. Whole sprite at most 16 colors (32 for big scenes). Check `inspect_canvas(image=false)`.
3. Shared shadows: reuse ONE very dark color (for example `#1a1c2c`) as the darkest step of every ramp. It unifies the piece instantly. Replace each ramp's darkest with it via `replace_color` at the end if needed.
4. Saturation peaks in midtones; highlights are pale, shadows are deep but never pure black (except a deliberate outline style).
5. Hero contrast: the focal point gets the most saturated color and the biggest value jump; background colors are desaturated and lighter.
6. Curated 16-color sets live in `palettes` when speed matters more than a custom look; `apply_palette` snaps stray colors afterward.
7. Measure, don't guess: `style_report` reports palette budget, ramp luma gaps, warm/cool hue shift, value-band shares, silhouette, outline, and dither numbers without touching the file. Use it beside `lint` to compare drafts and confirm a finish pass.
