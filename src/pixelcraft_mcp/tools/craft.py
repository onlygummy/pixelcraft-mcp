"""Craft tools: ramps, gradients, auto-shading, curves, SPAA, grids, mirroring, lint."""

from __future__ import annotations

from typing import Any

from PIL import ImageDraw

from pixelcraft_mcp.app import BATCH_OPS, tool
from pixelcraft_mcp.constants import MAX_DIM
from pixelcraft_mcp.core.color import build_ramp as build_color_ramp
from pixelcraft_mcp.core.color import color_hex, parse_color
from pixelcraft_mcp.core.curves import bezier_points
from pixelcraft_mcp.core.gradient import paint_gradient
from pixelcraft_mcp.core.grid import ascii_view as render_ascii_grid
from pixelcraft_mcp.core.grid import paint_grid as paint_ascii_grid
from pixelcraft_mcp.core.lint import lint as lint_image
from pixelcraft_mcp.core.metrics import style_report as measure_style
from pixelcraft_mcp.core.shading import (
    _color_masks,
    _resolve_form_ramp,
    _resolve_ramp,
    shade_bevel,
    shade_cylinder,
    shade_form,
    shade_sphere,
)
from pixelcraft_mcp.core.spaa import apply_spaa as apply_subpixel_aa
from pixelcraft_mcp.files import canvas_session, load_canvas, resolve_output, save_canvas
from pixelcraft_mcp.imageops import load_pixels
from pixelcraft_mcp.preview import ToolResult, quiet_results, result, text_result
from pixelcraft_mcp.schemas import (
    ApplyPaletteInput,
    AsciiViewInput,
    BuildRampInput,
    BuildRampResult,
    DrawCurveInput,
    DrawCurveResult,
    DrawGradientInput,
    DrawGradientResult,
    DrawPolygonInput,
    DrawPolygonResult,
    ExportPngInput,
    FinishPieceInput,
    FinishPieceResult,
    LintInput,
    LintResult,
    MirrorCanvasResult,
    MirrorDirection,
    MirrorInput,
    OutlineInput,
    PaintGridInput,
    PaintGridResult,
    ShadeMode,
    ShadeRegionInput,
    ShadeRegionResult,
    SpaaInput,
    SpaaResult,
    StyleReportInput,
    StyleReportResult,
)


@tool(
    "build_ramp",
    BuildRampInput,
    title="Build Color Ramp",
    result=BuildRampResult,
    read_only=True,
    destructive=False,
    tags={"craft", "reference"},
)
async def build_ramp(params: BuildRampInput) -> ToolResult:
    """Generate a professional dark->light shading ramp from one base color.

    Applies standard pixel-art color theory automatically: shadows get darker,
    more saturated, and hue-shift toward blue/violet; highlights get lighter,
    desaturate, and shift toward warm yellow. Build one ramp per material
    BEFORE drawing, then use only these colors. The base color sits at
    base_index; colors below it are shadows, above it highlights. Returns JSON
    {"ramp", "base_index", "base"}. On failure returns "Error: ...".
    """
    base = parse_color(params.color)
    ramp, base_idx = build_color_ramp(base, params.steps, params.hue_shift_deg)
    return text_result(
        {
            "ramp": [color_hex(c) for c in ramp],
            "base_index": base_idx,
            "base": color_hex(base),
        }
    )


@tool(
    "draw_gradient",
    DrawGradientInput,
    title="Draw Gradient",
    batch=True,
    tags={"craft", "drawing"},
    result=DrawGradientResult,
)
async def draw_gradient(params: DrawGradientInput) -> ToolResult:
    """Fill a rectangular region with a quantized, optionally dithered gradient.

    The go-to tool for skies, glows, water, and smooth shading over large
    areas. Pass a ramp from build_ramp as `colors`. 'linear' flows along
    angle_deg (90 = top-to-bottom sky); 'radial' spreads from a center point
    (glows, vignettes). dither='bayer4' gives the smoothest banding-free look.
    paint_over='opaque' shades existing art only; 'transparent' fills the
    empty background behind art. Including 'transparent' in `colors` makes
    that part of the gradient leave existing pixels untouched — end a radial
    glow with it to fade out over the background. Returns JSON {"canvas",
    "region", "kind", "pixels_painted"}; plus a rendered image when
    preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    colors = [parse_color(c) for c in params.colors]
    center = None
    if params.center_x is not None or params.center_y is not None:
        cx = params.center_x if params.center_x is not None else params.x + params.width // 2
        cy = params.center_y if params.center_y is not None else params.y + params.height // 2
        center = (float(cx), float(cy))
    painted = paint_gradient(
        img,
        (params.x, params.y, params.width, params.height),
        colors,
        params.kind.value,
        params.angle_deg,
        center,
        params.radius,
        params.dither.value,
        params.paint_over.value,
        parse_color(params.target) if params.target else None,
    )
    if painted == 0:
        raise ValueError(
            "no pixels painted — the region is outside the canvas or the "
            f"paint_over='{params.paint_over.value}' filter matched nothing."
        )
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "region": f"{params.width}x{params.height} at ({params.x},{params.y})",
        "kind": params.kind.value,
        "dither": params.dither.value,
        "pixels_painted": painted,
    }
    return result(payload, img, params, before)


@tool(
    "shade_region",
    ShadeRegionInput,
    title="Auto-Shade Region",
    result=ShadeRegionResult,
    idempotent=False,
    batch=True,
    tags={"craft", "drawing"},
)
async def shade_region(params: ShadeRegionInput) -> ToolResult:
    """Turn flat color regions into shaded 3D-looking forms in one call.

    Draw flat colors first, then shade: 'form' for any organic silhouette
    (creature bodies, foliage clumps, clouds, cloth — each lobe rounds on its
    own), 'sphere' for round masses (fruit, heads, orbs), 'cylinder_upright'
    for bottles/trunks/standing limbs, 'cylinder_side' for barrels/logs lying
    down, 'bevel' for flat-faced things (armor plates, crates, stone blocks) —
    bevel lightens bands near the lit edge and darkens near the far edge.

    The form modes (form/sphere/cylinder) keep proportions fixed: the base
    color always covers the largest share, shadows ~30%, highlights a small
    accent — so every object in a piece is shaded in the same style. A
    hue-shifted ramp is auto-built from each region's color (which stays the
    base) unless you pass one. Keep `light` identical across all calls for one
    artwork. Returns JSON {"canvas", "mode", "light",
    "regions_shaded", "pixels_shaded"}; plus a rendered image when
    preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    target = parse_color(params.target) if params.target else None
    explicit_ramp = [parse_color(c) for c in params.ramp] if params.ramp else None
    groups = _color_masks(img, target)
    if not groups:
        raise ValueError(
            "nothing to shade — no opaque pixels"
            + (f" of color {params.target}" if params.target else "")
            + " on the canvas. Lay down flat colors first."
        )
    if target is None and len(groups) > 32:
        raise ValueError(
            f"{len(groups)} distinct colors on canvas — too many to shade "
            "independently. Pass `target` to shade one color, or consolidate with "
            "apply_palette first."
        )
    total = 0
    for color, mask in groups:
        light = params.light.value
        if params.mode == ShadeMode.BEVEL:
            ramp, base_idx = _resolve_ramp(color, explicit_ramp, params.levels)
            total += shade_bevel(img, mask, ramp, base_idx, light, params.levels, params.band_px)
            continue
        ramp, base_idx = _resolve_form_ramp(color, explicit_ramp)
        if params.mode == ShadeMode.FORM:
            total += shade_form(img, mask, ramp, light, base_idx)
        elif params.mode == ShadeMode.SPHERE:
            total += shade_sphere(img, mask, ramp, light, base_idx)
        else:
            total += shade_cylinder(
                img,
                mask,
                ramp,
                light,
                base_idx=base_idx,
                upright=params.mode == ShadeMode.CYLINDER_UPRIGHT,
            )
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "mode": params.mode.value,
        "light": params.light.value,
        "regions_shaded": len(groups),
        "pixels_shaded": total,
    }
    return result(payload, img, params, before)


@tool(
    "draw_polygon",
    DrawPolygonInput,
    title="Draw Polygon",
    result=DrawPolygonResult,
    batch=True,
    tags={"craft", "drawing"},
)
async def draw_polygon(params: DrawPolygonInput) -> ToolResult:
    """Draw a filled or outlined polygon from a list of vertices.

    The cheapest way to block in an angular silhouette — mountains, a ship
    hull, a sword blade, a roof, a leaf — describing the whole shape in a
    handful of points instead of hundreds of pixels. The outline closes
    automatically. Combine with draw_curve for shapes that mix straight
    runs and organic bends. Returns JSON {"canvas", "vertices", "color",
    "filled"}; plus a rendered image when preview=true. On failure returns
    "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    color = parse_color(params.color)
    draw = ImageDraw.Draw(img)
    xy = [(pt.x, pt.y) for pt in params.points]
    if params.filled:
        draw.polygon(xy, fill=color)
    else:
        draw.polygon(xy, outline=color)
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "vertices": len(xy),
        "color": color_hex(color),
        "filled": params.filled,
    }
    return result(payload, img, params, before)


@tool(
    "draw_curve",
    DrawCurveInput,
    title="Draw Bezier Curve",
    batch=True,
    tags={"craft", "drawing"},
    result=DrawCurveResult,
)
async def draw_curve(params: DrawCurveInput) -> ToolResult:
    """Draw a smooth Bezier curve between two points.

    The tool for organic contours that lines and ellipses can't make: a
    dragon's neck, a torso's waist, hair, a hull's sheer, flame tongues, a
    tail. The curve bows from (x0,y0) toward the control point and on to
    (x1,y1); supply cx2/cy2 as well for an S-curve. Sampling is automatic and
    gap-free, so one call replaces dozens of pixel placements. Returns JSON
    {"canvas", "from", "to", "kind", "pixels_drawn"}; plus a rendered image
    when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    color = parse_color(params.color)
    cubic = params.cx2 is not None and params.cy2 is not None
    if (params.cx2 is None) != (params.cy2 is None):
        raise ValueError("give both cx2 and cy2 for a cubic curve, or neither for a quadratic.")
    pts = bezier_points(
        (params.x0, params.y0),
        (params.cx, params.cy),
        (params.x1, params.y1),
        (params.cx2, params.cy2) if cubic else None,
    )
    draw = ImageDraw.Draw(img)
    if len(pts) == 1:
        draw.point(pts[0], fill=color)
    else:
        draw.line(pts, fill=color, width=params.thickness, joint="curve")
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "from": f"({params.x0},{params.y0})",
        "to": f"({params.x1},{params.y1})",
        "kind": "cubic" if cubic else "quadratic",
        "pixels_drawn": len(pts),
    }
    return result(payload, img, params, before)


@tool(
    "apply_spaa",
    SpaaInput,
    title="Sub-Pixel Anti-Alias",
    result=SpaaResult,
    idempotent=False,
    batch=True,
    tags={"craft"},
)
async def apply_spaa(params: SpaaInput) -> ToolResult:
    """Soften diagonal staircase edges by placing intermediate pixels — the
    hand-finishing pass that separates polished pixel art from blocky art.

    Run it LAST, after outlining. It finds the elbow of each diagonal step and
    fills it at partial strength, so curves and diagonals read smooth without
    any blurring. On a transparent background it uses partial alpha rather
    than blending into an assumed backdrop, so the sprite still anti-aliases
    correctly over any background. Set interior=true to also smooth boundaries
    between flat color regions inside the art (skip on sprites under ~32px).
    Not idempotent — running it twice thickens the softening. Returns JSON
    {"canvas", "edge_pixels", "interior_pixels", "strength"}; plus a rendered
    image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    bg = parse_color(params.background) if params.background else None
    edge_n, interior_n = apply_subpixel_aa(img, params.strength, bg, params.edges, params.interior)
    if edge_n == 0 and interior_n == 0:
        raise ValueError(
            "no staircase corners found to anti-alias. The art may have no "
            "diagonal edges yet, or `background` doesn't match the actual backdrop "
            "color (omit it for transparent backgrounds)."
        )
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "edge_pixels": edge_n,
        "interior_pixels": interior_n,
        "strength": params.strength,
    }
    return result(payload, img, params, before)


@tool(
    "paint_grid",
    PaintGridInput,
    title="Paint ASCII Grid",
    result=PaintGridResult,
    batch=True,
    tags={"craft", "drawing"},
)
async def paint_grid(params: PaintGridInput) -> ToolResult:
    """Paint pixels from a text grid — the most reliable way to draw shapes.

    Write the art as strings, one character per pixel, with a legend mapping
    characters to colors. '.' and ' ' leave pixels untouched (so grids can
    layer over existing art); map a character to 'transparent' to erase.
    Example: rows=[".XX.", "XXXX"], legend={"X": "#b13e53"}, at (x, y).
    Rows may be different lengths. Far better than draw_pixels for any
    shape you can sketch as text — silhouettes, faces, patterns, texture.
    Returns JSON {"canvas", "at", "pixels_drawn", "skipped_out_of_bounds"?};
    plus a rendered image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    legend: dict[str, tuple[int, int, int, int]] = {}
    for ch, color in params.legend.items():
        if len(ch) != 1:
            raise ValueError(f"Legend key '{ch}' must be exactly one character.")
        legend[ch] = parse_color(color)
    if max(len(r) for r in params.rows) > MAX_DIM:
        raise ValueError(f"Rows longer than {MAX_DIM} characters are not allowed.")
    painted, skipped = paint_ascii_grid(img, params.x, params.y, params.rows, legend)
    if painted == 0:
        raise ValueError(
            f"nothing painted — all {skipped} grid cells fell outside the "
            f"{img.width}x{img.height} canvas (grid placed at ({params.x},{params.y}))."
            if skipped
            else "Error: nothing painted — the grid contains only '.'/' ' skip characters."
        )
    save_canvas(p, img)
    payload: dict[str, Any] = {
        "canvas": str(p),
        "at": f"({params.x},{params.y})",
        "pixels_drawn": painted,
    }
    if skipped:
        payload["skipped_out_of_bounds"] = skipped
    return result(payload, img, params, before)


@tool(
    "ascii_view",
    AsciiViewInput,
    title="ASCII View",
    read_only=True,
    destructive=False,
    tags={"craft", "inspection"},
)
async def ascii_view(params: AsciiViewInput) -> str:
    """Read the canvas as a character grid with exact coordinates — see every
    pixel as text instead of an image.

    Rows are labeled with y, columns with an x ruler, and each color gets a
    legend character ('.' = transparent). Use it to verify precise placement,
    find stray pixels, or inspect art when an image view is ambiguous. Capped
    at 16384 pixels (128x128) per view — pass a region for larger canvases.
    Returns the grid + legend as plain text. On failure returns "Error: ...".
    """
    _, img, _ = load_canvas(params.path)
    w = params.width if params.width is not None else img.width - params.x
    h = params.height if params.height is not None else img.height - params.y
    if params.x + w > img.width or params.y + h > img.height or w < 1 or h < 1:
        raise ValueError(
            f"region {w}x{h} at ({params.x},{params.y}) exceeds the "
            f"{img.width}x{img.height} canvas."
        )
    return render_ascii_grid(img, (params.x, params.y, w, h))


@tool(
    "mirror_canvas",
    MirrorInput,
    title="Mirror Half",
    result=MirrorCanvasResult,
    batch=True,
    tags={"craft", "drawing"},
)
async def mirror_canvas(params: MirrorInput) -> ToolResult:
    """Copy one half of the canvas onto the other, mirrored — draw half a
    symmetric subject (faces, characters, vehicles), then mirror it.

    'left_to_right' reflects the left half onto the right, etc. By default the
    mirror line is the canvas center (on odd sizes the center column/row stays
    as-is); pass `axis` to reflect across a specific column/row instead. After
    mirroring, break symmetry deliberately (weapon, lighting, pose). Returns
    JSON {"canvas", "direction", "axis"}; plus a rendered image when
    preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    horizontal = params.direction in (MirrorDirection.LEFT_TO_RIGHT, MirrorDirection.RIGHT_TO_LEFT)
    extent = img.width if horizontal else img.height
    axis2 = 2 * params.axis if params.axis is not None else extent - 1
    px = load_pixels(img)
    for y in range(img.height):
        for x in range(img.width):
            m = (axis2 - x, y) if horizontal else (x, axis2 - y)
            if not (0 <= m[0] < img.width and 0 <= m[1] < img.height):
                continue
            pos, mpos = (x, m[0]) if horizontal else (y, m[1])
            if params.direction in (MirrorDirection.LEFT_TO_RIGHT, MirrorDirection.TOP_TO_BOTTOM):
                if pos < mpos:
                    px[m] = px[x, y]
            else:
                if pos > mpos:
                    px[m] = px[x, y]
    save_canvas(p, img)
    payload = {
        "canvas": str(p),
        "direction": params.direction.value,
        "axis": params.axis if params.axis is not None else (extent - 1) / 2,
    }
    return result(payload, img, params, before)


@tool("lint", LintInput, title="Lint Pixel Art", result=LintResult, batch=True, tags={"craft"})
async def lint(params: LintInput) -> ToolResult:
    """Check a finished piece for the problems that make pixel art look
    inconsistent, with coordinates — and fix the safe ones with fix=true.

    Finds: near-duplicate colors (two shades nobody can tell apart, splitting
    one material into noise), stray pixels (lone low-contrast specks), colors
    over budget, stray semi-transparency, and a half-finished outline. Run it
    as the last step of every piece, after outline_sprite and
    apply_spaa; aim for score >= 90.

    Returns JSON {"canvas", "score", "colors", "near_duplicates", "strays",
    "outline_coverage", "issues", "fixed"?, "score_after"?}; plus a rendered
    image when preview=true. On failure returns "Error: ...".
    """
    p, img, before = load_canvas(params.path)
    report = lint_image(img, params.max_colors, params.fix)
    if params.fix:
        save_canvas(p, img)
        report["score_after"] = lint_image(img.copy(), params.max_colors)["score"]
    payload = {"canvas": str(p), **report}
    # The payload already is the lint report; skip the embedded review.
    return result(payload, img, params, before, review=False)


@tool(
    "style_report",
    StyleReportInput,
    title="Style Metrics Report",
    result=StyleReportResult,
    read_only=True,
    destructive=False,
    batch=True,
    tags={"craft", "inspection"},
)
async def style_report(params: StyleReportInput) -> ToolResult:
    """Measure how a finished canvas reads, without changing it — the style
    counterpart to lint (which finds things to fix).

    Reports: palette size against a budget, near-duplicate colors, pure
    black/white/neon colors, the luma ramp (range and largest gap between
    palette steps), value-band pixel shares (shadow/mid/highlight), how often
    lighter palette steps are warmer (hue-shift consistency), silhouette stats
    (opaque percent, bounding box, mirror symmetry), outline coverage, dither
    use, and tips. Use it to compare drafts or confirm a finish pass, with
    lint as the list of fixes. Returns JSON {"canvas", "colors", "budget",
    "over_budget", "near_duplicate_pairs", "pure_colors", "ramp", "value",
    "hue", "silhouette", "outline", "dither_percent", "tips"}. On failure
    returns "Error: ...".
    """
    p, img, _ = load_canvas(params.path)
    payload = {"canvas": str(p), **measure_style(img, params.max_colors)}
    return text_result(payload)


async def _run_op(name: str, params: Any) -> None:
    """Run another batch-eligible op and discard its envelope.

    finish_piece is a preset over existing tools, so it reuses their exact
    behaviour instead of duplicating the pixel logic.
    """
    await BATCH_OPS[name][1](params)


@tool(
    "finish_piece",
    FinishPieceInput,
    title="Finish Piece",
    result=FinishPieceResult,
    batch=True,
    idempotent=False,
    tags={"craft", "drawing"},
)
async def finish_piece(params: FinishPieceInput) -> ToolResult:
    """Finish a piece in one call: palette snap, outline, safe lint fix, SPAA,
    and export — the closing pass without a round trip per step.

    Steps run in the order that keeps pixels clean: optional palette snap,
    optional 1px outline, lint fix (merges near-duplicate colors and cleans
    stray specks), optional SPAA, then optional PNG export. Order matters:
    snapping before outlining keeps the outline color exact, and lint fixing
    before SPAA keeps the anti-aliased edge pixels from being merged away.
    Every step is opt-in except lint_fix; the response lists what ran in
    `applied`.

    Export takes either export_path for an exact file or export_name for a
    friendly base name: spaces become '_' and '@<export_scale>x.png' is
    appended, e.g. export_name='my gem' at scale 8 gives 'my_gem@8x.png' next
    to the canvas.

    Example: outline='selective', lint_fix=true, spaa=true,
    export_name='my gem'. Returns JSON {"canvas", "applied", "exported"?,
    "review"?}; `review` is the compact lint summary of the finished canvas
    unless review=false. Plus a rendered image when preview=true. On failure
    returns "Error: ...".
    """
    with canvas_session():
        p, _, before = load_canvas(params.path)
        applied: list[str] = []
        exported: str | None = None
        with quiet_results():
            if params.palette is not None:
                await _run_op(
                    "apply_palette", ApplyPaletteInput(path=str(p), palette=params.palette)
                )
                applied.append("palette")
            if params.outline is not None:
                await _run_op(
                    "outline_sprite",
                    OutlineInput(path=str(p), mode=params.outline, color=params.outline_color),
                )
                applied.append("outline")
            if params.lint_fix:
                await _run_op(
                    "lint", LintInput(path=str(p), max_colors=params.max_colors, fix=True)
                )
                applied.append("lint")
            if params.spaa:
                await _run_op("apply_spaa", SpaaInput(path=str(p), strength=params.spaa_strength))
                applied.append("spaa")
            if params.export_path is not None or params.export_name is not None:
                target = resolve_output(
                    params.export_path,
                    params.export_name,
                    source=p,
                    tag=f"@{params.export_scale}x",
                    ext=".png",
                )
                await _run_op(
                    "export_png",
                    ExportPngInput(path=str(p), out_path=str(target), scale=params.export_scale),
                )
                exported = str(target)
                applied.append("export")
        _, img, _ = load_canvas(params.path)
        payload: dict[str, Any] = {"canvas": str(p), "applied": applied}
        if exported is not None:
            payload["exported"] = exported
        return result(payload, img, params, before)
