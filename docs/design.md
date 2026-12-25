# Design

This page explains why `pixelcraft-mcp` is built the way it is, and what its
tools cost in tokens.

## Describe shapes, not pixels

Every tool exists so a model can express an artistic intent in one call instead
of hundreds of coordinates: a mountain is 5 polygon vertices, a neck is one
Bezier, a sky is one dithered gradient, and a shaded sphere is one
`shade_region` call. The staged workflow in `guide` mirrors how
pixel artists work, and `apply_spaa` is the finishing pass at the end.

## Staged workflow

`guide` walks through the stages: size, palette, silhouette, flats,
shading, details, finish. The tools carry pixel-art craft so models, including
small ones, produce good sprites: hue-shifted shading ramps, one-call
auto-shading (form, sphere, cylinder, bevel), dithered gradients, symmetry
mirroring, text-grid drawing and reading, curated palettes, and lint.

The server points clients at the workflow in its MCP instructions at connect
time, and publishes the guide as an Agent Skill named `pixel-art` for clients
that support MCP Skills. The craft guide lives as Markdown packaged at
`data/skills/pixel-art/`: `SKILL.md` (frontmatter `name` and `description`,
then the workflow body) and `references/<topic>.md`. `data/guides.py` loads
those files with `importlib.resources`; `skills.py` builds the Skill with
`Skill.from_files` and adds `references/palettes.md` generated from
`PALETTES`. The `guide` and `palettes` tools read the same files and data, so
the tool and the skill cannot drift apart; `guide` remains the always-available
tool interface.

Every tool publishes a typed output schema, and data tools return matching
`structuredContent` alongside the JSON text, so clients can read results
without parsing prose.

## Token cost

A finished piece is 20-30 operations. The dominant cost is round trips, not
tool schemas: the tool schemas are about 18k tokens, sent once and cached by
the client, while every separate call re-sends the whole conversation. The
tools follow from that:

- `batch` is the default way to draw. Send a whole stage as one call;
  its output is byte-identical to individual calls.
- `preview_diff: true` returns only the region that changed, roughly 90% fewer
  image tokens while iterating.
- High-level tools are preferred over pixel lists.
- `canvas_info` takes `top_n` to trim its palette report.

Client-side settings help too: prompt caching (tool schemas are a stable prefix
and cache well) and per-session tool allow-listing. Tool descriptions are
deliberately not compressed, because they carry craft guidance (light
direction, material recipes, when to dither) that helps smaller models draw
well.
