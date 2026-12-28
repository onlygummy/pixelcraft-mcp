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
tool schemas; the tools follow from that:

- `batch` is the default way to draw. Send a whole stage as one call; its
  output is byte-identical to individual calls.
- `preview_diff: true` implies `preview: true` and returns only the region that
  changed, roughly 90% fewer image tokens while iterating; it falls back to the
  full canvas when the change is large.
- High-level tools are preferred over pixel lists.
- `inspect_canvas` takes `top_n` to trim its palette report.

Client-side settings help too: prompt caching (the visible tool list is a
stable prefix and caches well) and per-session tool allow-listing. Tool
descriptions are deliberately not compressed, because they carry craft guidance
(light direction, material recipes, when to dither) that helps smaller models
draw well.

### Tool discovery

MCP clients send the whole visible tool list on every request. In the
original 42-tool measurement, the full list took 134,733 characters (about 34k
tokens). The server now registers 50 tools and `app.py` attaches FastMCP's
`BM25SearchTransform(max_results=5, always_visible=CORE_TOOLS,
search_result_serializer=serialize_tools_for_output_markdown)`. `CORE_TOOLS`
names 13 always-visible workflow tools; with the transform's synthetic
`search_tools` and `call_tool`, the listing has 15 tools. The original visible listing measured 44,862
characters (about 11k tokens), roughly 67% less. Hidden tool schemas
cost tokens only when searched.

Considered options:

- Trim tool descriptions: rejected, because the craft guidance is the product.
- FastMCP experimental Code Mode: needs the extra `monty` dependency and a
  sandbox, and overlaps the existing `batch` tool.
- Strip output schemas globally with `ResponseLimitingMiddleware`: breaks the
  outputSchema contract.
- Cache responses globally: stale after mutations or external file edits.

A client that calls a hidden tool directly still works, but the FastMCP client
logs a warning that the tool is not listed and skips structured-content
validation; going through `call_tool` avoids that.

### Canvas session in batch and finish_piece

Each operation used to reload and re-save the PNG and compute a full-canvas
review plus preview, so a 20-operation batch on a 256x256 canvas took seconds.
`batch` and `finish_piece` now run inside `files.canvas_session()` and
`preview.quiet_results()`. The session holds canvases in memory for the request
and flushes dirty images to disk once at exit; `load_canvas` returns working
copies so a failed operation cannot leave partial in-memory mutations, and
earlier successful operations still flush when a later one fails. Nested
sessions, such as `finish_piece` inside `batch`, reuse the active session.
`quiet_results()` skips each sub-operation's result envelope, preview, and
review, so the final result carries one review of the final canvas.

Measured with 20 `draw_line` operations: a 64x64 batch took 29.8 ms with
`review=true` and 19.4 ms with `review=false`, down from 427.2 ms and 226.1 ms;
at 256x256 the same batch took 75.9 ms and 24.2 ms, down from 2293.0 ms and
2137.1 ms. `finish_piece` on 64x64 with `lint_fix=true` took 38.4 ms.

Rejected alternatives: a persistent or global canvas cache across calls (stale
after mutations or external file edits), changing `batch` semantics (operations
still run in order and failures are still reported in `failed`), and disabling
review by default (the final review stays).

### Work folder layout

When the user has not chosen where files go, tools and guidance keep one work
folder per piece: the master canvas, scaled PNG and GIF exports, spritesheet,
and rig JSON in the folder root, and frame PNGs in a `frames/` subfolder beside
the master. When one folder holds several pieces, frames go in
`<name>_frames/` instead so frame files do not clash.

```text
<work folder>/
  <name>_<width>x<height>.png  master canvas
  <name>@<scale>x.png          scaled PNG export
  <name>@<scale>x.gif          GIF export
  <name>_sheet.png             spritesheet
  <name>_rig.json              rig JSON for animated pieces
  frames/                      frame PNGs
```

Precedence: an explicit user path or argument (`path`, `out_path`, `out_dir`,
`export_path`, `name`) wins exactly and files are never moved or reorganized; a
user-supplied folder for the piece keeps the master, exports, and rig in that
folder with frames in `<folder>/frames/` unless the user asked for a flat
folder; with no location at all, the layout applies relative to the server
working directory. The guidance lives in `INSTRUCTIONS`, Stage 0 of `SKILL.md`,
`references/animation.md`, tool and schema descriptions, and `docs/tools.md`.
The layout keeps deliverables apart from intermediate frames without moving
files.

Rejected alternatives: auto-moving or reorganizing existing files after a
call; a mandatory per-piece subfolder for every piece; and making
`render_motion.out_dir` optional with a `frames/` default in this pass. The
tools still require `out_dir` on `render_motion` and `slice_spritesheet`, and
an omitted `render_motion.export_path` still defaults to `<out_dir>/<prefix>.gif`
(or `.png`), so callers point `export_path` at the root when frames go in
`frames/`.
