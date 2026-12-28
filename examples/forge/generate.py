"""Rebuild the README showcase through Pixelcraft's stdio MCP server.

Run from the repository root: uv run python examples/forge/generate.py
"""

from __future__ import annotations

import asyncio
import base64
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from fastmcp import Client
from fastmcp.client.transports import StdioTransport

OUT = Path(__file__).resolve().parent
SIZE = (112, 72)
P = {
    "ink": "#191725",
    "deep": "#221c2f",
    "purple": "#30243b",
    "wall": "#433047",
    "mortar": "#4d364b",
    "brick": "#573b50",
    "brick_top": "#684857",
    "wood": "#673d43",
    "wood_light": "#92564d",
    "floor": "#473044",
    "floor_light": "#5f3c4d",
    "blue_black": "#1d2440",
    "blue": "#2b3758",
    "blue_hill": "#39486a",
    "blue_far": "#495c80",
    "glass": "#7789a8",
    "moon": "#cbdace",
    "iron_shadow": "#344055",
    "iron": "#546a80",
    "iron_light": "#829aa4",
    "teal_dark": "#19434d",
    "teal": "#28626b",
    "teal_light": "#428481",
    "skin_shadow": "#a95e56",
    "skin": "#d78b64",
    "skin_light": "#f5b384",
    "rust": "#7e3c43",
    "red": "#b45448",
    "orange_dark": "#ba5946",
    "orange": "#ef854e",
    "amber": "#ffb85e",
    "cream": "#ffe1a5",
}


def color(name):
    return P.get(name, name)


def op(name, **params):
    return {"op": name, "params": params}


def rect(x, y, w, h, c):
    return op("draw_shape", shape="rect", x=x, y=y, width=w, height=h, color=color(c))


def ellipse(x, y, w, h, c):
    return op("draw_shape", shape="ellipse", x=x, y=y, width=w, height=h, color=color(c))


def line(x, y, x1, y1, c, width=1):
    return op("draw_shape", shape="line", x0=x, y0=y, x1=x1, y1=y1, color=color(c), thickness=width)


def polygon(c, *points):
    return op(
        "draw_shape", shape="polygon", points=[{"x": x, "y": y} for x, y in points], color=color(c)
    )


def grid(x, y, rows, legend):
    return op("paint_grid", x=x, y=y, rows=rows, legend={k: color(v) for k, v in legend.items()})


def points(pixels):
    return op("draw_pixels", pixels=[{"x": x, "y": y, "color": color(c)} for x, y, c in pixels])


def gradient(x, y, w, h, colors, **options):
    return op(
        "draw_gradient",
        x=x,
        y=y,
        width=w,
        height=h,
        colors=[color(c) for c in colors],
        dither="bayer4",
        **options,
    )


async def call(client, tool, **params):
    # Use the same named tool entry points and input schemas as an external client.
    listed = {
        "render_sprite",
        "inspect_canvas",
        "batch",
        "define_rig",
        "render_motion",
        "check_loop",
        "export_png",
        "export_gif",
        "export_spritesheet",
    }
    if tool in listed:
        result = await client.call_tool(tool, {"params": params})
    else:
        result = await client.call_tool(
            "call_tool", {"name": tool, "arguments": {"params": params}}
        )
    if result.is_error:
        raise RuntimeError(f"{tool}: {result.content[0].text}")
    data = result.structured_content
    if data is None:
        data = json.loads(result.content[0].text)
    return data, result.content


async def batch(client, path, operations, **options):
    # Keep large scenes within the server's per-batch operation limit.
    for i in range(0, len(operations), 100):
        section = operations[i : i + 100]
        data, _ = await call(
            client, "batch", path=str(path), operations=section, review=False, **options
        )
        if data["ok"] != len(section) or data.get("failed"):
            raise RuntimeError(f"Drawing batch failed for {path}: {data}")


async def image(client, path, scale, **options):
    _, content = await call(client, "inspect_canvas", path=str(path), scale=scale, **options)
    return next(base64.b64decode(item.data) for item in content if item.type == "image")


async def snapshot(client, path, output, scale):
    await call(client, "export_png", path=str(path), out_path=str(output), scale=scale)


def architecture():
    return [
        op("create_canvas", width=112, height=72, background=color("deep"), overwrite=True),
        rect(0, 0, 112, 53, "wall"),
        rect(0, 52, 112, 20, "floor"),
        rect(0, 0, 112, 7, "ink"),
        rect(0, 49, 112, 4, "deep"),
        rect(6, 11, 34, 34, "ink"),
        rect(9, 14, 28, 27, "blue_black"),
        rect(88, 4, 12, 26, "deep"),
        polygon("deep", (81, 26), (103, 26), (108, 32), (108, 58), (77, 58), (77, 32)),
        rect(83, 39, 19, 14, "orange_dark"),
        rect(5, 49, 31, 13, "deep"),
        polygon("ink", (45, 59), (46, 45), (48, 34), (52, 29), (60, 30), (66, 37), (66, 58)),
        polygon("ink", (69, 48), (87, 48), (83, 53), (81, 54), (82, 60), (71, 60), (72, 56)),
    ]


def room_color():
    ops = [
        gradient(0, 7, 112, 44, ["deep", "wall", "mortar"], angle_deg=0),
        rect(6, 11, 34, 34, "ink"),
        rect(8, 13, 30, 29, "wood_light"),
        gradient(10, 15, 26, 25, ["blue_black", "blue", "blue_hill"]),
        ellipse(27, 17, 5, 5, "moon"),
        polygon("blue_far", (10, 32), (18, 24), (24, 29), (30, 24), (35, 29), (35, 39), (10, 39)),
        polygon(
            "blue", (10, 36), (14, 30), (20, 33), (26, 31), (29, 35), (35, 31), (35, 39), (10, 39)
        ),
        line(9, 29, 37, 29, "ink", 2),
        line(22, 14, 22, 41, "ink", 2),
        line(8, 13, 37, 13, "wood_light"),
        line(7, 42, 39, 42, "wood_light"),
        rect(5, 43, 36, 2, "deep"),
        gradient(0, 52, 112, 20, ["floor", "purple"]),
        ellipse(65, 54, 46, 14, "floor_light"),
        ellipse(81, 55, 26, 6, "#81464b"),
        rect(0, 49, 112, 3, "deep"),
        line(0, 51, 111, 51, "wood"),
        rect(87, 5, 14, 23, "ink"),
        rect(89, 7, 10, 19, "brick"),
        polygon("ink", (80, 25), (103, 25), (108, 31), (108, 57), (77, 57), (77, 32)),
        polygon("brick", (81, 27), (102, 27), (106, 32), (106, 55), (79, 55), (79, 33)),
        polygon("brick_top", (81, 28), (102, 28), (104, 31), (80, 31)),
        polygon(
            "ink", (84, 53), (84, 43), (87, 38), (91, 36), (97, 36), (101, 39), (103, 44), (103, 53)
        ),
        gradient(
            86, 42, 15, 10, ["cream", "orange", "rust"], kind="radial", center_x=94, center_y=50
        ),
        rect(84, 52, 20, 2, "orange_dark"),
        line(86, 52, 101, 52, "orange"),
        rect(5, 48, 31, 3, "ink"),
        rect(6, 48, 29, 1, "wood_light"),
        rect(8, 51, 3, 12, "wood"),
        rect(31, 51, 3, 12, "wood"),
        rect(9, 54, 24, 2, "wood"),
        rect(9, 56, 23, 1, "deep"),
        rect(45, 59, 39, 3, "deep"),
        polygon(
            "ink",
            (67, 48),
            (87, 48),
            (84, 52),
            (81, 53),
            (81, 56),
            (84, 59),
            (71, 59),
            (71, 57),
            (73, 55),
            (73, 53),
            (69, 52),
        ),
        polygon(
            "iron_shadow",
            (69, 49),
            (85, 49),
            (83, 51),
            (80, 52),
            (80, 56),
            (82, 58),
            (73, 58),
            (74, 55),
            (74, 52),
            (70, 51),
        ),
        line(68, 49, 85, 49, "iron_light"),
        line(74, 52, 80, 52, "iron"),
        line(73, 57, 81, 57, "iron"),
        rect(73, 59, 11, 2, "wood"),
    ]
    for y in range(10, 48, 6):
        for x in range(42 + (y % 4), 85, 13):
            ops.extend(
                (
                    line(x, y, min(x + 8, 85), y, "purple"),
                    line(x + 1, y + 1, min(x + 6, 85), y + 1, "brick"),
                )
            )
    for x in (0, 42, 73, 110):
        ops.extend((rect(x, 7, 2, 42, "deep"), line(x + 2, 7, x + 2, 48, "wood")))
    for x in (1, 27, 51, 77, 103):
        ops.append(line(x, 55, max(0, (x - 56) * 2 + 56), 71, "purple"))
    for y in (57, 63, 70):
        ops.append(line(0, y, 111, y, "purple"))
    # Reinforce the furnace and anvil in front of wall and floor patterns.
    ops.extend(
        [
            rect(86, 10, 2, 16, "ink"),
            line(89, 15, 98, 15, "wood_light"),
            line(89, 21, 98, 21, "wood_light"),
            rect(87, 7, 15, 2, "deep"),
            line(81, 32, 104, 32, "wood"),
            line(80, 37, 87, 37, "wood_light"),
            line(100, 36, 105, 36, "wood_light"),
            line(80, 47, 84, 47, "wood_light"),
            line(104, 46, 105, 46, "wood_light"),
            rect(77, 54, 31, 3, "brick_top"),
            line(80, 54, 105, 54, "wood_light"),
            rect(80, 57, 28, 2, "deep"),
            polygon(
                "ink",
                (67, 48),
                (87, 48),
                (84, 52),
                (81, 53),
                (81, 56),
                (84, 59),
                (71, 59),
                (71, 57),
                (73, 55),
                (73, 53),
                (69, 52),
            ),
            polygon(
                "iron_shadow",
                (69, 49),
                (85, 49),
                (83, 51),
                (80, 52),
                (80, 56),
                (82, 58),
                (73, 58),
                (74, 55),
                (74, 52),
                (70, 51),
            ),
            line(68, 49, 85, 49, "iron_light"),
            line(74, 52, 80, 52, "iron"),
            line(73, 57, 81, 57, "iron"),
            rect(73, 59, 11, 2, "wood"),
        ]
    )
    return ops


def props():
    return [
        grid(
            14,
            17,
            ["*......", ".......", "....+..", ".......", "..+...."],
            {"*": "moon", "+": "glass"},
        ),
        grid(
            6,
            44,
            [
                "...oo....www....b..",
                "..oyyo...wuw...bb..",
                "..oyyo..wwww..bbb..",
                ".ooooy..w..w..bbbb.",
            ],
            {"o": "wood", "y": "amber", "w": "iron_shadow", "u": "iron", "b": "teal"},
        ),
        grid(
            13,
            53,
            ["...ooo....", "..oyyoo...", "..oyooy...", "..ooooy...", "...ooo...."],
            {"o": "wood", "y": "wood_light"},
        ),
        rect(39, 29, 9, 2, "wood"),
        line(43, 20, 43, 34, "iron_shadow", 2),
        line(43, 22, 43, 28, "iron_light"),
        line(39, 21, 44, 21, "iron"),
        rect(66, 12, 6, 12, "ink"),
        rect(67, 13, 4, 9, "wood"),
        grid(67, 14, [".oo.", "oyyo", "oyyo", ".oo."], {"o": "orange_dark", "y": "amber"}),
        line(0, 6, 111, 6, "wood"),
        line(3, 7, 108, 7, "brick_top"),
        points(
            [
                (x, y, "brick_top")
                for x, y in (
                    (2, 58),
                    (7, 64),
                    (18, 67),
                    (24, 64),
                    (30, 69),
                    (35, 61),
                    (38, 66),
                    (43, 63),
                    (56, 64),
                    (62, 69),
                    (66, 62),
                    (89, 66),
                    (93, 62),
                    (98, 68),
                    (105, 64),
                )
            ]
        ),
        points([(x, y, "orange_dark") for x, y in ((87, 58), (96, 60), (100, 59), (102, 62))]),
    ]


POSES = [
    ((63, 34), (67, 27), (66, 19)),
    ((63, 33), (65, 25), (61, 18)),
    ((63, 33), (65, 25), (61, 18)),
    ((65, 34), (69, 28), (72, 22)),
    ((66, 37), (72, 36), (78, 32)),
    ((65, 41), (70, 45), (77, 47)),
    ((65, 41), (70, 44), (76, 43)),
    ((65, 39), (71, 39), (77, 37)),
    ((64, 37), (70, 35), (74, 29)),
    ((63, 35), (68, 31), (69, 23)),
]
DURATIONS = [90, 100, 110, 70, 55, 65, 70, 90, 90, 85]


def smith(index):
    elbow, hand, hammer = POSES[index]
    ex, ey = elbow
    hx, hy = hand
    tx, ty = hammer
    flame = [0, 2, 1, 0, 1, 2, 3, 1, 2, 1][index]
    return [
        # Ember bed and animated flame tongues.
        polygon(
            "orange_dark",
            (87, 51),
            (88, 46),
            (90, 45),
            (92, 47),
            (94, 41 - flame),
            (97, 46),
            (99, 44),
            (101, 51),
        ),
        polygon(
            "orange", (88, 51), (90, 48), (92, 49), (94, 44 - flame), (96, 48), (99, 49), (100, 51)
        ),
        polygon("amber", (90, 51), (93, 48), (95, 47 - flame), (97, 50), (99, 51)),
        rect(93, 50, 4, 1, "cream"),
        ellipse(42, 59, 25, 4, "ink"),
        # Trousers, boots and light-catching apron.
        polygon(
            "ink",
            (47, 44),
            (61, 44),
            (63, 55),
            (64, 59),
            (59, 61),
            (54, 59),
            (53, 54),
            (50, 59),
            (44, 60),
            (44, 56),
        ),
        polygon(
            "iron_shadow",
            (48, 49),
            (59, 48),
            (61, 55),
            (63, 58),
            (57, 58),
            (55, 53),
            (52, 53),
            (49, 58),
            (46, 58),
        ),
        rect(45, 58, 6, 2, "wood"),
        rect(58, 58, 6, 2, "wood"),
        line(45, 58, 50, 58, "wood_light"),
        line(58, 58, 63, 58, "wood_light"),
        polygon(
            "ink", (49, 34), (57, 33), (62, 36), (64, 45), (62, 53), (47, 54), (45, 49), (46, 40)
        ),
        polygon("teal_dark", (49, 36), (58, 35), (61, 38), (62, 46), (60, 51), (48, 52), (47, 48)),
        polygon("teal", (53, 39), (59, 38), (61, 47), (59, 50), (50, 51), (50, 46)),
        line(57, 40, 59, 47, "teal_light"),
        line(49, 47, 59, 47, "wood"),
        rect(54, 47, 2, 1, "amber"),
        # Kerchief and face, author-drawn as a compact pixel grid.
        grid(
            46,
            24,
            [
                "....oooo....",
                "..oohhhhoo..",
                ".ohhhHHHhho.",
                ".orrRRRRrro.",
                ".oorrrrrrRo.",
                "..ohhshsss.",
                "..ohHsHssSo",
                "..ohhsHsHSs",
                "...ohhsssso",
                "...oHHHssoo",
                "..orRRRro...",
                ".orr..oo....",
                ".or.........",
            ],
            {
                "o": "ink",
                "h": "wood",
                "H": "wood_light",
                "r": "rust",
                "R": "red",
                "s": "skin_shadow",
                "S": "skin_light",
            },
        ),
        points([(55, 30, "ink"), (56, 31, "skin"), (55, 32, "skin"), (50, 28, "orange_dark")]),
        # Far hand holds the hot blank with tongs.
        line(58, 39, 63, 44, "ink", 5),
        line(58, 39, 64, 44, "teal_light", 3),
        line(63, 44, 67, 45, "skin_shadow", 3),
        line(64, 43, 67, 44, "skin_light"),
        line(66, 45, 73, 48, "iron_shadow"),
        line(68, 45, 74, 48, "iron_light"),
        line(73, 47, 81, 47, "orange_dark", 2),
        line(74, 47, 80, 47, "amber"),
        # Hammer arm and beveled iron head.
        line(59, 37, ex, ey, "ink", 5),
        line(ex, ey, hx, hy, "ink", 5),
        line(59, 37, ex, ey, "teal", 3),
        line(ex, ey, hx, hy, "skin_shadow", 3),
        line(ex, ey - 1, hx, hy - 1, "skin"),
        rect(hx - 1, hy - 1, 3, 3, "skin_light"),
        line(hx, hy, tx, ty, "ink", 3),
        line(hx, hy, tx, ty, "wood_light"),
        rect(tx - 3, ty - 2, 7, 4, "ink"),
        rect(tx - 2, ty - 2, 5, 2, "iron"),
        line(tx - 2, ty - 2, tx + 2, ty - 2, "iron_light"),
    ]


def sparks(index):
    if index not in (4, 5, 6, 7, 8):
        return []
    age = index - 4
    if age == 0:
        return [points([(80, 45, "amber"), (82, 47, "cream"), (75, 45, "orange")])]
    particles = (
        (77 + age * 2, 46 - age * 3),
        (80 + age * 3, 46 - age),
        (75 - age * 2, 48 - age * 2),
        (79 + age, 45 - age * 4),
        (82 + age * 3, 49 + age),
        (73 - age, 48 + age),
    )
    glow = "cream" if age == 1 else "amber" if age < 4 else "orange"
    ops = [points([(x, y, glow if i < 4 else "orange") for i, (x, y) in enumerate(particles)])]
    if age == 1:
        ops.extend(
            [
                line(75, 47, 72, 43, "orange"),
                line(80, 46, 84, 44, "amber"),
                rect(76, 46, 5, 2, "cream"),
            ]
        )
    return ops


async def copy(client, source, dest, width, height, dest_x=0, dest_y=0, *, x=0, y=0):
    await call(
        client,
        "copy_region",
        path=str(source),
        dest_path=str(dest),
        x=x,
        y=y,
        width=width,
        height=height,
        dest_x=dest_x,
        dest_y=dest_y,
        mode="replace",
        review=False,
    )


async def make_canvas(client, path, width, height, background="transparent"):
    await batch(
        client,
        path,
        [
            op(
                "create_canvas",
                width=width,
                height=height,
                background=color(background),
                overwrite=True,
            )
        ],
    )


async def forge(client, tmp):
    stage = tmp / "stage.pixelcraft"
    stages = []
    for name, operations in (
        ("blockout", architecture()),
        ("lighting", room_color() + smith(5)),
        ("finish", props() + sparks(5)),
    ):
        await batch(client, stage, operations)
        shot = tmp / f"{name}.png"
        await snapshot(client, stage, shot, 1)
        stages.append(shot)
    strip = tmp / "process.pixelcraft"
    await make_canvas(client, strip, 112 * 3 + 4, 72, "ink")
    for i, shot in enumerate(stages):
        await copy(client, shot, strip, *SIZE, i * 114, 0)
    await snapshot(client, strip, OUT / "forge_process@3x.png", 3)

    backdrop = tmp / "room.pixelcraft"
    await batch(client, backdrop, architecture() + room_color() + props())
    paths = []
    for index in range(len(POSES)):
        frame = tmp / f"forge_{index:02}.png"
        await make_canvas(client, frame, *SIZE)
        await copy(client, backdrop, frame, *SIZE)
        await batch(client, frame, smith(index))
        paths.append(str(frame))

    project = OUT / "ember_forge.pixelcraft"
    await call(
        client,
        "import_project",
        path=str(project),
        source=paths[2],
        frame_paths=paths,
        durations_ms=DURATIONS,
        overwrite=True,
    )
    for index in range(len(POSES)):
        effects = sparks(index)
        if effects:
            await batch(client, project, effects, frame_index=index)

    await call(
        client,
        "export_gif",
        project=str(project),
        scale=5,
        out_path=str(OUT / "ember_forge@5x.gif"),
    )
    await call(
        client,
        "export_spritesheet",
        project=str(project),
        columns=5,
        out_path=str(OUT / "ember_forge_sheet.png"),
    )
    loop, _ = await call(client, "check_loop", project=str(project))
    assert loop["loop"]["seam"]["verdict"] == "clean", loop

    spark_shot = tmp / "impact.png"
    spark_shot.write_bytes(await image(client, project, 1, frame_index=5))
    comparison = tmp / "comparison.pixelcraft"
    await make_canvas(client, comparison, 102, 30, "ink")
    await copy(client, paths[5], comparison, 50, 30, x=52, y=25)
    await copy(client, spark_shot, comparison, 50, 30, 52, 0, x=52, y=25)
    await snapshot(client, comparison, OUT / "strike_comparison@4x.png", 4)
    diff, _ = await call(
        client,
        "compare_canvas",
        before=paths[5],
        after=str(spark_shot),
        expected_region={"x": 52, "y": 25, "width": 50, "height": 30},
    )
    assert diff["changed"] > 0 and diff["outside_region"] == 0, diff
    return loop["loop"]["seam"]["verdict"], diff["changed"]


async def materials(client, tmp):
    atlas = tmp / "material_display.pixelcraft"
    await make_canvas(client, atlas, 96, 32, "ink")
    for x, material, border, inner in (
        (0, "wood", "#583c46", ["#493342", "#3d2c3b", "#322738"]),
        (32, "iron", "#3b4b68", ["#34445e", "#2d3a53", "#263148"]),
        (64, "gold", "#62424c", ["#503b4a", "#443140", "#38293a"]),
    ):
        art = tmp / f"{material}.png"
        params, _ = await call(
            client,
            "render_sprite",
            path=str(art),
            recipe={"material": material},
            overwrite=True,
            review=False,
        )
        await batch(
            client,
            atlas,
            [
                rect(x + 1, 1, 30, 30, "purple"),
                rect(x + 2, 2, 28, 28, border),
                gradient(
                    x + 3,
                    3,
                    26,
                    26,
                    inner,
                    kind="radial",
                    center_x=x + 15,
                    center_y=13,
                ),
                line(x + 4, 27, x + 27, 27, "wall"),
                rect(x + 11, 26, 10, 1, border),
                points(
                    [
                        (x + 4, 4, "wood_light"),
                        (x + 27, 4, "wood_light"),
                        (x + 4, 26, "wood"),
                        (x + 27, 26, "wood"),
                    ]
                ),
            ],
        )
        # Compositing the recipe master leaves the padded display card visible.
        await call(
            client,
            "copy_region",
            path=str(art),
            dest_path=str(atlas),
            x=0,
            y=0,
            width=16,
            height=16,
            dest_x=x + 8,
            dest_y=7,
            mode="over",
            review=False,
        )
        inspected, _ = await call(
            client,
            "inspect_canvas",
            path=str(art),
            image=False,
            components=True,
            edge_contrast=True,
        )
        assert params["recipe"]["material"] == material
        assert inspected["components"]["count"] == 1
        assert inspected["edge_contrast"]["contacts"] > 0
    await snapshot(client, atlas, OUT / "sword_materials@5x.png", 5)

    rigged = OUT / "iron_sword.pixelcraft"
    await call(
        client, "render_sprite", path=str(rigged), recipe={"material": "iron"}, overwrite=True
    )
    await call(
        client,
        "define_rig",
        source=str(rigged),
        frame_width=24,
        frame_height=24,
        parts=[
            {
                "name": "blade",
                "x": 0,
                "y": 0,
                "width": 16,
                "height": 16,
                "at_x": 4,
                "at_y": 4,
                "pivot_x": 8,
                "pivot_y": 8,
            }
        ],
        overwrite=True,
        preview=False,
    )
    # Combine a gentle tilt and a one-pixel-per-frame vertical bob.
    motion, _ = await call(
        client,
        "render_motion",
        project=str(rigged),
        frames=12,
        custom={
            "blade": {
                "angle": [[0, 0], [0.25, 9], [0.5, 0], [0.75, -9]],
                "dy": [[0, 0], [0.25, -3], [0.5, 0], [0.75, 3]],
            }
        },
        ground_lock=False,
        preview=False,
        duration_ms=120,
        overwrite=True,
    )
    assert motion["loop"]["seam"]["verdict"] == "clean", motion["loop"]
    master, _ = await call(client, "inspect_canvas", path=str(rigged), components=True, image=False)
    for index in range(motion["frames"]):
        frame, _ = await call(
            client,
            "inspect_canvas",
            path=str(rigged),
            frame_index=index,
            components=True,
            image=False,
        )
        assert frame["components"]["pixels"] == master["components"]["pixels"], frame
    await call(
        client, "export_gif", project=str(rigged), scale=5, out_path=str(OUT / "iron_sword@5x.gif")
    )


async def tiles(client, tmp):
    tile = tmp / "tile.pixelcraft"
    await make_canvas(client, tile, 16, 16, "deep")
    # Repeat a stone inset with paired boundary colors so both axes match.
    await batch(
        client,
        tile,
        [
            polygon("ink", (0, 3), (3, 0), (12, 0), (15, 3), (15, 12), (12, 15), (3, 15), (0, 12)),
            polygon(
                "purple", (1, 4), (4, 1), (11, 1), (14, 4), (14, 11), (11, 14), (4, 14), (1, 11)
            ),
            line(2, 5, 5, 2, "brick_top"),
            line(5, 2, 10, 2, "brick_top"),
            line(5, 13, 11, 13, "ink"),
            line(13, 6, 13, 10, "deep"),
            polygon("wood", (7, 4), (11, 8), (8, 11), (4, 8)),
            polygon("amber", (7, 5), (10, 8), (8, 10), (5, 8)),
            points([(7, 6, "cream"), (8, 9, "orange"), (4, 11, "wall"), (10, 4, "mortar")]),
        ],
    )
    data, _ = await call(client, "inspect_canvas", path=str(tile), image=False, tile_seams=True)
    seams = data["tile_seams"]
    assert not seams["left_right"]["count"] and not seams["top_bottom"]["count"], seams
    (OUT / "forge_tile_repeat.png").write_bytes(await image(client, tile, 1, tile_preview=True))


async def main():
    transport = StdioTransport(command=sys.executable, args=["-m", "pixelcraft_mcp"])
    with TemporaryDirectory(prefix="pixelcraft-forge-") as directory:
        tmp = Path(directory)
        async with Client(transport) as client:
            await materials(client, tmp)
            seam, changed = await forge(client, tmp)
            await tiles(client, tmp)
    print(f"Forge loop: {seam}. Impact changed pixels: {changed}. Tile edge mismatches: 0.")


if __name__ == "__main__":
    asyncio.run(main())
