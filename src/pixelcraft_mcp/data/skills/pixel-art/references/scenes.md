# Scenes

A scene is 3 flat layers plus consistent light, not a photo.

1. Layers: background (sky or far), midground (subject), foreground (frame elements). Draw back to front. Background: lighter, desaturated, less contrast (aerial perspective); foreground: darkest, most saturated.
2. Sky: `draw_gradient`, 3-5 ramp colors, vertical, `dither='bayer4'`. Sunset: use the `slso8` palette as-is.
3. Sun or key light: declare its position; it tints everything's highlight ramp warm (raise `hue_shift_deg` to about 25 when building ramps for a sunny scene); shadows share one cool color. Cast shadows all point the same way, opposite the sun, hugging the ground plane.
4. The subject gets the scene's strongest value contrast and sharpest outline; background objects get no outline and 2-3 colors each.
5. Ground: horizontal texture bands getting sparser with distance; anchor every standing object with a contact shadow.
6. Readability check: call `inspect_canvas` and squint; if the subject does not pop instantly, darken the background or brighten the subject's rim.
