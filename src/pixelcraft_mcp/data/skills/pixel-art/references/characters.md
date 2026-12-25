# Characters

Order of operations matters more than talent.

1. Proportions by canvas height (heroic): head 1/3.5, shoulders 2 heads wide, hands at mid-thigh. Chibi or cute: head 1/2. Pick one and stay with it.
2. Silhouette first as one dark shape. The pose must read with zero interior detail: gaps between arm and body, asymmetric stance, oversized signature props (sword, shield). Exaggerate; timid poses vanish at pixel scale.
3. Symmetry: front-facing? Draw the left half, call `mirror_canvas` (`'left_to_right'`), then break symmetry with the weapon, props, or lighting.
4. Flats: 3-4 material groups max (skin, armor, cloth, leather). Big readable shapes beat costume accuracy.
5. Shade: `cylinder` for limbs and torso, `sphere` for head, `bevel` for armor. Same light everywhere. Then AO: darkest step where limbs meet the body, under the chin, under the belt.
6. Face at 64px and under: eyes = 2px dark plus 1px white catch-light, brow line, no mouth or a 1px shadow. Do not model the nose.
7. Finish: selective outline plus a ground shadow ellipse so the character does not float.
8. Named characters: get the 2-3 iconic features right (mask eyes, chest emblem, color split) and simplify everything else aggressively.
