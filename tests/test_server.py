"""Server layer: tool surface, previews, batch dispatch, and exports.

Runs through an in-memory FastMCP client, so it exercises the same tool schema
and content blocks an MCP client sees. Run: python -m unittest discover -s tests
"""

import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastmcp import Client
from fastmcp.skills import SkillsClientExtension
from PIL import Image, ImageDraw

from pixelcraft_mcp.app import CORE_TOOLS
from pixelcraft_mcp.data.guides import GUIDE_TOPICS, GUIDES, skill_files
from pixelcraft_mcp.data.palettes import PALETTES
from pixelcraft_mcp.imageops import load_pixels
from pixelcraft_mcp.preview import review_canvas
from pixelcraft_mcp.server import mcp
from pixelcraft_mcp.skills import SKILL_NAME

EXPECTED_TOOL_COUNT = 50
EXPECTED_VISIBLE_TOOL_COUNT = len(CORE_TOOLS) + 2
EXPECTED_OUTPUT_SCHEMA_TOOLS = 50
CAPABILITY_TAGS = {
    "craft",
    "drawing",
    "canvas",
    "animation",
    "inspection",
    "export",
    "reference",
}


def list_tools():
    async def run():
        async with Client(mcp) as client:
            return await client.list_tools()

    return asyncio.run(run())


def registered_tools():
    """All registered tools, bypassing the search transform's visible listing."""

    async def run():
        return await mcp._list_tools()

    return asyncio.run(run())


def call(name, params, *, raise_on_error=True):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(name, {"params": params}, raise_on_error=raise_on_error)

    return asyncio.run(run())


def call_args(name, arguments, *, raise_on_error=True):
    """Call a tool with raw top-level arguments (synthetic search tools)."""

    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(name, arguments, raise_on_error=raise_on_error)

    return asyncio.run(run())


def server_session():
    """Instructions and serverInfo as a client sees them."""

    async def run():
        async with Client(mcp) as client:
            return client.instructions, client.server_info

    return asyncio.run(run())


def tool_tags():
    """Server-side tags, which the MCP wire schema does not carry."""
    names = [t.name for t in registered_tools()]

    async def run():
        tags = {}
        for name in names:
            tool = await mcp.get_tool(name)
            assert tool is not None, name
            tags[name] = tool.tags
        return tags

    return asyncio.run(run())


class UnifiedToolsTest(unittest.TestCase):
    def setUp(self):
        folder = self.enterContext(tempfile.TemporaryDirectory())
        self.path = Path(folder) / "drawing.png"
        self.legacy = Path(folder) / "legacy.png"

    def test_shape_matches_existing_tools_directly_and_through_batch(self):
        line = {"x0": -2, "y0": 1, "x1": 7, "y1": 5}
        bounds = {"x": 1, "y": 2, "width": 6, "height": 5, "filled": False}
        curve = {**line, "cx": 2, "cy": 7}
        cases = [
            ("line", {**line, "thickness": 2}),
            ("rect", bounds),
            ("ellipse", bounds),
            ("polygon", {"points": [{"x": 0, "y": 2}, {"x": 5, "y": 0}, {"x": 8, "y": 8}]}),
            ("curve", curve),
            ("curve", {**curve, "cx2": 5, "cy2": 1}),
        ]
        for shape, geometry in cases:
            with self.subTest(shape=shape, geometry=geometry):
                background = Image.new("RGBA", (16, 16))
                background.save(self.path)
                background.save(self.legacy)
                args = {**geometry, "color": "#c22e2e"}
                legacy = call(f"draw_{shape}", {"path": str(self.legacy), **args})
                drawn = call("draw_shape", {"path": str(self.path), "shape": shape, **args})
                self.assertEqual(
                    drawn.structured_content,
                    {**legacy.structured_content, "canvas": str(self.path)},
                )
                with Image.open(self.legacy) as expected, Image.open(self.path) as actual:
                    self.assertEqual(actual.tobytes(), expected.tobytes())
                background.save(self.path)
                batched = call(
                    "batch",
                    {
                        "path": str(self.path),
                        "operations": [{"op": "draw_shape", "params": {"shape": shape, **args}}],
                    },
                )
                self.assertEqual(batched.structured_content["ok"], 1)
                with Image.open(self.legacy) as expected, Image.open(self.path) as actual:
                    self.assertEqual(actual.tobytes(), expected.tobytes())

    def test_shape_validation_keeps_canvas_unchanged(self):
        Image.new("RGBA", (16, 16)).save(self.path)
        before = self.path.read_bytes()
        cases = [
            {"shape": "triangle"},
            {"shape": "rect", "x": 0, "y": 0, "width": 1, "height": 0},
            {"shape": "line", "x0": 0, "y0": 0, "x1": 4, "y1": 4, "filled": False},
            {"shape": "curve", "x0": 0, "y0": 0, "x1": 4, "y1": 4, "cx": 1, "cy": 3, "cx2": 2},
        ]
        for args in cases:
            with self.subTest(args=args):
                direct = call("draw_shape", {"path": str(self.path), **args}, raise_on_error=False)
                self.assertTrue(direct.is_error)
                batch = call(
                    "batch",
                    {
                        "path": str(self.path),
                        "operations": [{"op": "draw_shape", "params": args}],
                    },
                )
                self.assertEqual(batch.structured_content["ok"], 0)
                self.assertIn("draw_shape", batch.structured_content["failed"][0])
                self.assertEqual(self.path.read_bytes(), before)

    def test_shape_proxy_preserves_preview_diff_and_review_flag(self):
        Image.new("RGBA", (16, 16)).save(self.path)
        drawn = call_args(
            "call_tool",
            {
                "name": "draw_shape",
                "arguments": {
                    "params": {
                        "path": str(self.path),
                        "shape": "rect",
                        "x": 1,
                        "y": 2,
                        "width": 2,
                        "height": 2,
                        "preview_diff": True,
                        "review": False,
                    }
                },
            },
        )
        self.assertTrue(any(item.type == "image" for item in drawn.content))
        self.assertIn("changed region", drawn.content[0].text)
        self.assertNotIn('"review"', drawn.content[0].text)

    def test_inspection_combines_existing_views_without_editing_canvas(self):
        img = Image.new("RGBA", (16, 16))
        img.putpixel((1, 2), (194, 46, 46, 255))
        img.save(self.path)
        before = self.path.read_bytes()
        args = {"path": str(self.path), "top_n": 2}
        region = {"x": 1, "y": 2, "width": 2, "height": 2}
        info = call("canvas_info", args).structured_content
        ascii_view = call("ascii_view", {"path": str(self.path), **region})
        options = {"scale": 4, "grid": True}
        rendered = call("view_canvas", {"path": str(self.path), **options})
        combined = call("inspect_canvas", {**args, **options, "ascii_region": region})
        self.assertEqual(
            combined.structured_content,
            {**info, **options, "ascii": ascii_view.content[0].text},
        )
        self.assertEqual(combined.content[1].data, rendered.content[1].data)
        text_only = call("inspect_canvas", {**args, "image": False})
        self.assertEqual(text_only.structured_content, info)
        self.assertEqual([item.type for item in text_only.content], ["text"])
        invalid = call("inspect_canvas", {**args, "ascii_region": {"x": 16}}, raise_on_error=False)
        self.assertTrue(invalid.is_error)
        self.assertIn("exceeds", invalid.content[0].text)
        self.assertEqual(self.path.read_bytes(), before)


class ToolSurfaceTest(unittest.TestCase):
    def test_registers_all_tools(self):
        tools = registered_tools()
        names = {t.name for t in tools}
        self.assertEqual(len(tools), EXPECTED_TOOL_COUNT)
        for name in ("create_canvas", "batch", "render_motion", "guide"):
            self.assertIn(name, names)

    def test_lists_core_tools_plus_search_interface(self):
        tools = list_tools()
        names = {t.name for t in tools}
        self.assertEqual(len(tools), EXPECTED_VISIBLE_TOOL_COUNT)
        self.assertEqual(names, set(CORE_TOOLS) | {"search_tools", "call_tool"})

    def test_every_registered_tool_has_description_and_params_schema(self):
        for tool in registered_tools():
            self.assertTrue(tool.description and tool.description.strip(), tool.name)
            self.assertTrue(tool.title and tool.title.strip(), tool.name)
            props = tool.parameters.get("properties", {})
            self.assertIn("params", props, tool.name)

    def test_search_interface_tools_have_schemas(self):
        tools = {t.name: t for t in list_tools()}
        self.assertTrue(tools["search_tools"].description)
        self.assertIn("query", tools["search_tools"].input_schema["properties"])
        self.assertTrue(tools["call_tool"].description)
        props = tools["call_tool"].input_schema["properties"]
        self.assertIn("name", props)
        self.assertIn("arguments", props)

    def test_output_schema_count(self):
        with_schema = [t.name for t in registered_tools() if t.output_schema]
        self.assertEqual(len(with_schema), EXPECTED_OUTPUT_SCHEMA_TOOLS)

    def test_search_finds_hidden_tool_and_proxy_calls_it(self):
        found = call_args("search_tools", {"query": "draw a rectangle"})
        text = "\n".join(getattr(item, "text", "") for item in found.content)
        self.assertIn("draw_rect", text)
        self.assertIn("Parameters", text)
        with tempfile.TemporaryDirectory() as tmp:
            canvas = Path(tmp) / "proxy.png"
            created = call_args(
                "call_tool",
                {
                    "name": "create_canvas",
                    "arguments": {"params": {"path": str(canvas), "width": 4, "height": 4}},
                },
            )
            body = "\n".join(getattr(item, "text", "") for item in created.content)
            self.assertIn('"width": 4', body)
            self.assertTrue(canvas.exists())

    def test_search_finds_unified_drawing(self):
        queries = {
            "draw a rectangle": "draw_shape",
            "draw an ellipse": "draw_shape",
            "draw a Bézier curve": "draw_shape",
        }
        for query, name in queries.items():
            with self.subTest(query=query):
                found = call_args("search_tools", {"query": query})
                self.assertIn(f"### {name}", found.content[0].text)

    def test_output_schemas_describe_data_payloads(self):
        tools = {t.name: t for t in registered_tools()}
        expected = {
            "create_canvas": {"canvas", "width", "height", "background", "review"},
            "draw_rect": {"canvas", "rect", "color", "filled", "preview", "review"},
            "finish_piece": {"canvas", "applied", "exported", "review"},
            "draw_curve": {"canvas", "from", "to", "kind", "pixels_drawn"},
            "batch": {"canvas", "ok", "pixels_changed", "failed", "review"},
            "view_canvas": {"canvas", "width", "height", "scale", "grid"},
            "canvas_info": {
                "canvas",
                "width",
                "height",
                "unique_colors",
                "has_transparency",
                "top_colors",
            },
            "export_png": {"source", "exported", "scale", "width", "height"},
            "define_rig": {
                "rig",
                "source",
                "frame_size",
                "parts",
                "uncovered_pixels",
                "warning",
            },
            "render_motion": {
                "rig",
                "source",
                "motion",
                "frames",
                "frame_size",
                "ground_lock",
                "out_dir",
                "frame_paths",
                "loop",
                "next",
                "unused_motion_parts",
                "preview",
            },
            "check_loop": {"frames", "frame_size", "loop", "preview"},
            "style_report": {
                "canvas",
                "colors",
                "budget",
                "over_budget",
                "near_duplicate_pairs",
                "pure_colors",
                "ramp",
                "value",
                "hue",
                "silhouette",
                "outline",
                "dither_percent",
                "tips",
            },
            "palettes": {"palettes", "tip", "name", "colors", "notes"},
            "search_recipes": {"revision", "categories", "styles", "recipes", "total"},
            "get_recipe": {"revision", "recipe"},
        }
        for name, fields in expected.items():
            schema = tools[name].output_schema
            self.assertEqual(schema["type"], "object", name)
            self.assertTrue(fields <= set(schema["properties"]), name)
        for name in ("guide", "ascii_view"):
            self.assertEqual(set(tools[name].output_schema["properties"]), {"result"}, name)

    def test_server_instructions_and_info(self):
        instructions, info = server_session()
        self.assertIn("guide", instructions)
        self.assertIn("batch", instructions)
        self.assertIn("search_tools", instructions)
        self.assertIn("underscores", instructions)
        self.assertIn(".pixelcraft project", instructions)
        self.assertIn("import_project", instructions)
        self.assertEqual(info.name, "pixelcraft_mcp")
        self.assertIn("pixel art", info.description.lower())
        self.assertEqual(info.website_url, "https://github.com/onlygummy/pixelcraft-mcp")

    def test_tools_have_capability_tags(self):
        tags = tool_tags()
        self.assertEqual(tags["batch"], {"craft", "drawing"})
        self.assertEqual(tags["create_canvas"], {"drawing", "canvas"})
        self.assertEqual(tags["export_gif"], {"export", "animation"})
        self.assertEqual(tags["check_loop"], {"animation", "inspection"})
        self.assertEqual(tags["style_report"], {"craft", "inspection"})
        self.assertEqual(tags["finish_piece"], {"craft", "drawing"})
        self.assertEqual(tags["guide"], {"craft", "reference"})
        for name, value in tags.items():
            self.assertTrue(value, name)
            self.assertTrue(value <= CAPABILITY_TAGS, name)


class PreviewTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.canvas = self.dir / "sprite.png"

    def tearDown(self):
        self._tmp.cleanup()

    def test_create_canvas_reports_dimensions(self):
        res = call("create_canvas", {"path": str(self.canvas), "width": 8, "height": 8})
        payload = json.loads(res.content[0].text)
        self.assertEqual((payload["width"], payload["height"]), (8, 8))
        self.assertEqual(res.structured_content, payload)
        self.assertFalse(res.is_error)
        self.assertTrue(self.canvas.exists())

    def test_preview_diff_alone_returns_cropped_image(self):
        call("create_canvas", {"path": str(self.canvas), "width": 32, "height": 32})
        res = call(
            "draw_rect",
            {
                "path": str(self.canvas),
                "x": 1,
                "y": 1,
                "width": 4,
                "height": 4,
                "color": "crimson",
                "preview_diff": True,
            },
        )
        kinds = [type(item).__name__ for item in res.content]
        self.assertEqual(kinds, ["TextContent", "ImageContent"])
        payload = json.loads(res.content[0].text)
        self.assertIn("changed region", payload["preview"])
        self.assertEqual(res.structured_content, payload)

    def test_view_canvas_returns_structured_summary(self):
        call("create_canvas", {"path": str(self.canvas), "width": 8, "height": 8})
        res = call("view_canvas", {"path": str(self.canvas), "grid": True})
        self.assertEqual(
            [type(item).__name__ for item in res.content], ["TextContent", "ImageContent"]
        )
        self.assertEqual(res.structured_content["width"], 8)
        self.assertTrue(res.structured_content["grid"])

    def test_edits_carry_review_and_can_opt_out(self):
        call("create_canvas", {"path": str(self.canvas), "width": 16, "height": 16})
        res = call(
            "draw_rect",
            {
                "path": str(self.canvas),
                "x": 4,
                "y": 4,
                "width": 8,
                "height": 8,
                "color": "crimson",
            },
        )
        review = res.structured_content["review"]
        self.assertEqual(review["colors"], 1)
        self.assertIn("score", review)
        self.assertEqual(review["issues"], [])

        off = call(
            "draw_rect",
            {
                "path": str(self.canvas),
                "x": 0,
                "y": 0,
                "width": 2,
                "height": 2,
                "color": "crimson",
                "review": False,
            },
        )
        self.assertNotIn("review", off.structured_content)

    def test_create_canvas_omits_review_when_empty(self):
        res = call("create_canvas", {"path": str(self.canvas), "width": 8, "height": 8})
        self.assertNotIn("review", res.structured_content)

    def test_create_canvas_rejects_spaces_in_name(self):
        spaced = self.dir / "my gem.png"
        res = call(
            "create_canvas",
            {"path": str(spaced), "width": 8, "height": 8},
            raise_on_error=False,
        )
        self.assertTrue(res.is_error)
        self.assertIn("contains whitespace", res.content[0].text)
        self.assertFalse(spaced.exists())

    def test_create_canvas_friendly_name_builds_master_filename(self):
        res = call(
            "create_canvas",
            {"name": str(self.dir / "my gem"), "width": 16, "height": 16},
        )
        expected = self.dir / "my_gem_16x16.png"
        self.assertEqual(res.structured_content["canvas"], str(expected))
        self.assertTrue(expected.exists())

        both = call(
            "create_canvas",
            {
                "path": str(self.canvas),
                "name": str(self.dir / "other"),
                "width": 8,
                "height": 8,
            },
            raise_on_error=False,
        )
        self.assertTrue(both.is_error)
        self.assertIn("not both", both.content[0].text)

    def test_export_png_name_and_source_derived_names(self):
        master = self.dir / "test_gem_16x16.png"
        call("create_canvas", {"name": str(self.dir / "test gem"), "width": 16, "height": 16})
        self.assertTrue(master.exists())

        named = call(
            "export_png",
            {"path": str(master), "name": str(self.dir / "my gem"), "scale": 4},
        )
        self.assertEqual(named.structured_content["exported"], str(self.dir / "my_gem@4x.png"))
        self.assertTrue((self.dir / "my_gem@4x.png").exists())

        derived = call("export_png", {"path": str(master), "scale": 8})
        self.assertEqual(derived.structured_content["exported"], str(self.dir / "test_gem@8x.png"))
        self.assertTrue((self.dir / "test_gem@8x.png").exists())

        both = call(
            "export_png",
            {
                "path": str(master),
                "out_path": str(self.dir / "exact.png"),
                "name": "gem",
            },
            raise_on_error=False,
        )
        self.assertTrue(both.is_error)
        self.assertIn("not both", both.content[0].text)

    def test_export_rejects_spaces_in_output_or_new_folder_name(self):
        call("create_canvas", {"path": str(self.canvas), "width": 8, "height": 8})
        for out in (self.dir / "gem out.png", self.dir / "my exports" / "gem.png"):
            res = call(
                "export_png",
                {"path": str(self.canvas), "out_path": str(out)},
                raise_on_error=False,
            )
            self.assertTrue(res.is_error, out)
            self.assertIn("contains whitespace", res.content[0].text)
            self.assertFalse(out.exists())

    def test_missing_canvas_returns_error_text(self):
        res = call(
            "canvas_info",
            {"path": str(self.dir / "nope.png")},
            raise_on_error=False,
        )
        self.assertTrue(res.is_error)
        self.assertIsNone(res.structured_content)
        self.assertTrue(res.content[0].text.startswith("Error: No canvas at"))


class BatchAndExportTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.canvas = self.dir / "batch.png"
        call("create_canvas", {"path": str(self.canvas), "width": 8, "height": 8})

    def tearDown(self):
        self._tmp.cleanup()

    def test_batch_runs_operations_in_order(self):
        res = call(
            "batch",
            {
                "path": str(self.canvas),
                "operations": [
                    {
                        "op": "draw_rect",
                        "params": {"x": 0, "y": 0, "width": 4, "height": 4, "color": "#ff0000"},
                    },
                    {"op": "replace_color", "params": {"find": "#ff0000", "replace": "#00ff00"}},
                ],
            },
        )
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["ok"], 2)
        self.assertEqual(payload["pixels_changed"], 16)
        self.assertEqual(res.structured_content, payload)
        info_res = call("canvas_info", {"path": str(self.canvas)})
        info = json.loads(info_res.content[0].text)
        self.assertEqual(info_res.structured_content, info)
        counts = {item["color"]: item["count"] for item in info["top_colors"]}
        self.assertEqual(counts.get("#00ff00"), 16)

    def test_batch_reports_a_failing_operation(self):
        res = call(
            "batch",
            {
                "path": str(self.canvas),
                "operations": [
                    {
                        "op": "draw_rect",
                        "params": {"x": 0, "y": 0, "width": 2, "height": 2, "color": "#ff0000"},
                    },
                    {"op": "replace_color", "params": {"find": "#123456", "replace": "#00ff00"}},
                ],
            },
        )
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["ok"], 1)
        self.assertEqual(len(payload["failed"]), 1)
        self.assertIn("no pixels of color", payload["failed"][0])
        self.assertEqual(res.structured_content, payload)
        self.assertFalse(res.is_error)
        info = call("canvas_info", {"path": str(self.canvas)}).structured_content
        counts = {item["color"]: item["count"] for item in info["top_colors"]}
        self.assertEqual(counts.get("#ff0000"), 4)

    def test_batch_reviews_only_the_final_canvas(self):
        with patch("pixelcraft_mcp.preview.review_canvas", wraps=review_canvas) as review:
            res = call(
                "batch",
                {
                    "path": str(self.canvas),
                    "operations": [
                        {
                            "op": "draw_rect",
                            "params": {"x": 0, "y": 0, "width": 2, "height": 2, "color": "#ff0000"},
                        },
                        {
                            "op": "draw_rect",
                            "params": {"x": 4, "y": 4, "width": 2, "height": 2, "color": "#00ff00"},
                        },
                    ],
                },
            )
        self.assertEqual(res.structured_content["ok"], 2)
        self.assertEqual(review.call_count, 1)

    def test_batch_rejects_unknown_operation(self):
        res = call(
            "batch",
            {"path": str(self.canvas), "operations": [{"op": "teleport", "params": {}}]},
            raise_on_error=False,
        )
        self.assertTrue(res.is_error)
        self.assertIsNone(res.structured_content)
        self.assertTrue(res.content[0].text.startswith("Error: unknown operation"))

    def test_batch_can_create_draw_review_and_export_in_one_call(self):
        fresh = self.dir / "fresh.png"
        out = self.dir / "fresh@4x.png"
        res = call(
            "batch",
            {
                "path": str(fresh),
                "operations": [
                    {"op": "create_canvas", "params": {"width": 8, "height": 8}},
                    {
                        "op": "draw_rect",
                        "params": {
                            "x": 1,
                            "y": 1,
                            "width": 4,
                            "height": 4,
                            "color": "crimson",
                        },
                    },
                    {"op": "style_report", "params": {}},
                    {"op": "export_png", "params": {"out_path": str(out), "scale": 4}},
                ],
            },
        )
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["ok"], 4)
        self.assertIn("review", payload)
        self.assertNotIn("pixels_changed", payload)
        with Image.open(out) as img:
            self.assertEqual(img.size, (32, 32))

    def test_batch_missing_canvas_without_create_errors(self):
        res = call(
            "batch",
            {
                "path": str(self.dir / "missing.png"),
                "operations": [
                    {"op": "draw_rect", "params": {"x": 0, "y": 0, "width": 2, "height": 2}}
                ],
            },
            raise_on_error=False,
        )
        self.assertTrue(res.is_error)
        self.assertIn("No canvas at", res.content[0].text)

    def test_gif_and_spritesheet_name_builds_filenames(self):
        frame2 = self.dir / "frame2.png"
        call("create_canvas", {"path": str(frame2), "width": 8, "height": 8})
        call(
            "draw_rect",
            {
                "path": str(self.canvas),
                "x": 0,
                "y": 0,
                "width": 2,
                "height": 2,
                "color": "#ff0000",
            },
        )
        frames = [str(self.canvas), str(frame2)]
        gif = call("export_gif", {"frame_paths": frames, "name": str(self.dir / "walk cycle")})
        self.assertEqual(gif.structured_content["exported"], str(self.dir / "walk_cycle@1x.gif"))
        self.assertTrue((self.dir / "walk_cycle@1x.gif").exists())

        sheet = call(
            "export_spritesheet",
            {"frame_paths": frames, "name": str(self.dir / "walk cycle")},
        )
        self.assertEqual(
            sheet.structured_content["exported"], str(self.dir / "walk_cycle_sheet.png")
        )
        self.assertTrue((self.dir / "walk_cycle_sheet.png").exists())

    def test_export_png_upscales_nearest(self):
        out = self.dir / "sprite@4x.png"
        call(
            "draw_pixels",
            {
                "path": str(self.canvas),
                "pixels": [
                    {"x": 0, "y": 0, "color": "#ff0000"},
                    {"x": 1, "y": 0, "color": "#0000ff"},
                ],
            },
        )
        res = call("export_png", {"path": str(self.canvas), "out_path": str(out), "scale": 4})
        payload = json.loads(res.content[0].text)
        self.assertEqual((payload["width"], payload["height"]), (32, 32))
        self.assertEqual(res.structured_content, payload)
        with Image.open(out) as img:
            px = load_pixels(img.convert("RGBA"))
            self.assertEqual(img.size, (32, 32))
            self.assertEqual(px[0, 0][:3], (255, 0, 0))
            self.assertEqual(px[7, 0][:3], (0, 0, 255))


class CraftToolsTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.canvas = self.dir / "craft.png"
        call("create_canvas", {"path": str(self.canvas), "width": 16, "height": 16})

    def tearDown(self):
        self._tmp.cleanup()

    def test_grid_ramp_spaa_and_lint_tools_run(self):
        ramp = call("build_ramp", {"color": "#c22e2e"})
        self.assertEqual(len(ramp.structured_content["ramp"]), 5)

        painted = call(
            "paint_grid",
            {
                "path": str(self.canvas),
                "x": 0,
                "y": 0,
                "rows": ["XX", "X."],
                "legend": {"X": "#c22e2e"},
            },
        )
        self.assertEqual(painted.structured_content["pixels_drawn"], 3)

        view = call("ascii_view", {"path": str(self.canvas), "width": 2, "height": 2})
        self.assertIn("#c22e2e", view.content[0].text)

        spaa = call("apply_spaa", {"path": str(self.canvas)})
        self.assertGreater(spaa.structured_content["edge_pixels"], 0)

        report = call("lint", {"path": str(self.canvas), "fix": True})
        self.assertIn("score", report.structured_content)

        style = call("style_report", {"path": str(self.canvas)})
        payload = json.loads(style.content[0].text)
        self.assertEqual(payload["canvas"], str(self.canvas))
        self.assertIn("tips", payload)
        self.assertEqual(style.structured_content, payload)
        self.assertFalse(style.is_error)

    def test_finish_piece_runs_steps_and_exports(self):
        call(
            "paint_grid",
            {
                "path": str(self.canvas),
                "x": 2,
                "y": 2,
                "rows": ["XX", "X."],
                "legend": {"X": "#c22e2e"},
            },
        )
        out = self.dir / "finished@4x.png"
        res = call(
            "finish_piece",
            {
                "path": str(self.canvas),
                "outline": "selective",
                "lint_fix": True,
                "spaa": True,
                "export_path": str(out),
                "export_scale": 4,
            },
        )
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["applied"], ["outline", "lint", "spaa", "export"])
        self.assertEqual(payload["exported"], str(out))
        self.assertIn("review", payload)
        self.assertEqual(res.structured_content, payload)
        with Image.open(out) as img:
            self.assertEqual(img.size, (64, 64))

    def test_finish_piece_export_name_builds_scaled_filename(self):
        call(
            "paint_grid",
            {
                "path": str(self.canvas),
                "x": 2,
                "y": 2,
                "rows": ["XX", "X."],
                "legend": {"X": "#c22e2e"},
            },
        )
        res = call(
            "finish_piece",
            {
                "path": str(self.canvas),
                "outline": "solid",
                "lint_fix": True,
                "export_name": str(self.dir / "my gem"),
                "export_scale": 4,
            },
        )
        payload = json.loads(res.content[0].text)
        self.assertIn("export", payload["applied"])
        self.assertEqual(payload["exported"], str(self.dir / "my_gem@4x.png"))
        self.assertTrue((self.dir / "my_gem@4x.png").exists())

    def test_finish_piece_can_run_inside_batch(self):
        res = call(
            "batch",
            {
                "path": str(self.canvas),
                "operations": [
                    {
                        "op": "paint_grid",
                        "params": {
                            "x": 2,
                            "y": 2,
                            "rows": ["XX", "X."],
                            "legend": {"X": "#c22e2e"},
                        },
                    },
                    {"op": "finish_piece", "params": {"outline": "solid", "lint_fix": True}},
                ],
            },
        )
        self.assertEqual(res.structured_content["ok"], 2)
        self.assertIn("review", res.structured_content)


class LoopCheckTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def write_frames(self, xs):
        paths = []
        for i, x in enumerate(xs):
            img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
            ImageDraw.Draw(img).rectangle([x, 0, x + 1, 1], fill=(200, 40, 40, 255))
            path = self.dir / f"f{i:02d}.png"
            img.save(path)
            paths.append(str(path))
        return paths

    def test_check_loop_reports_clean_seam(self):
        paths = self.write_frames([0, 1, 0, 1])
        res = call("check_loop", {"frame_paths": paths})
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["frames"], 4)
        self.assertEqual(payload["loop"]["seam"]["verdict"], "clean")
        self.assertEqual(len(payload["loop"]["transitions"]), 4)
        self.assertEqual(res.structured_content, payload)

    def test_check_loop_reports_jump(self):
        paths = self.write_frames([0, 1, 2])
        res = call("check_loop", {"frame_paths": paths})
        self.assertEqual(res.structured_content["loop"]["seam"]["verdict"], "jump")


class RenderMotionTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self._tmp.name)
        self.canvas = self.dir / "sprite.png"
        self.rig = self.dir / "sprite_rig.json"
        call("create_canvas", {"path": str(self.canvas), "width": 16, "height": 16})
        call(
            "draw_rect",
            {
                "path": str(self.canvas),
                "x": 5,
                "y": 5,
                "width": 6,
                "height": 6,
                "color": "crimson",
                "filled": True,
            },
        )

    def tearDown(self):
        self._tmp.cleanup()

    def define_body_rig(self):
        defined = call(
            "define_rig",
            {
                "rig_path": str(self.rig),
                "source": str(self.canvas),
                "parts": [{"name": "body", "x": 5, "y": 5, "width": 6, "height": 6}],
                "preview": False,
            },
        )
        self.assertFalse(defined.is_error)

    def test_rig_and_out_dir_reject_spaces(self):
        res = call(
            "define_rig",
            {
                "rig_path": str(self.dir / "sprite rig.json"),
                "source": str(self.canvas),
                "parts": [{"name": "body", "x": 5, "y": 5, "width": 6, "height": 6}],
                "preview": False,
            },
            raise_on_error=False,
        )
        self.assertTrue(res.is_error)
        self.assertIn("contains whitespace", res.content[0].text)

        self.define_body_rig()
        spaced_dir = self.dir / "my frames"
        res = call(
            "render_motion",
            {
                "rig_path": str(self.rig),
                "motion": "bob",
                "out_dir": str(spaced_dir),
                "preview": False,
            },
            raise_on_error=False,
        )
        self.assertTrue(res.is_error)
        self.assertIn("contains whitespace", res.content[0].text)
        self.assertFalse(spaced_dir.exists())

    def test_render_motion_reports_clean_loop(self):
        self.define_body_rig()
        out_dir = self.dir / "frames"
        res = call(
            "render_motion",
            {
                "rig_path": str(self.rig),
                "motion": "bob",
                "out_dir": str(out_dir),
                "preview": False,
            },
        )
        payload = json.loads(res.content[0].text)
        self.assertFalse(res.is_error)
        self.assertEqual(payload["motion"], "bob")
        self.assertEqual(payload["frames"], 4)
        self.assertEqual(payload["loop"]["seam"]["verdict"], "clean")
        self.assertEqual(res.structured_content, payload)
        self.assertEqual(len(list(out_dir.glob("frame_f*.png"))), 4)
        self.assertNotIn("exported", payload)

    def test_render_motion_exports_gif_in_same_call(self):
        self.define_body_rig()
        out_dir = self.dir / "frames"
        gif = self.dir / "walk.gif"
        res = call(
            "render_motion",
            {
                "rig_path": str(self.rig),
                "motion": "bob",
                "out_dir": str(out_dir),
                "preview": False,
                "export": "gif",
                "export_path": str(gif),
                "duration_ms": 120,
            },
        )
        payload = res.structured_content
        self.assertEqual(payload["export_kind"], "gif")
        self.assertEqual(payload["exported"], str(gif))
        with Image.open(gif) as img:
            self.assertEqual(getattr(img, "n_frames", 1), 4)

    def test_render_motion_exports_spritesheet_to_default_path(self):
        self.define_body_rig()
        out_dir = self.dir / "frames"
        res = call(
            "render_motion",
            {
                "rig_path": str(self.rig),
                "motion": "bob",
                "out_dir": str(out_dir),
                "preview": False,
                "export": "spritesheet",
                "export_scale": 2,
                "sheet_columns": 2,
            },
        )
        payload = res.structured_content
        sheet = out_dir / "frame.png"
        self.assertEqual(payload["export_kind"], "spritesheet")
        self.assertEqual(payload["exported"], str(sheet))
        with Image.open(sheet) as img:
            self.assertEqual(img.size, (64, 64))


class ReferenceAndSkillTest(unittest.TestCase):
    def test_palettes_and_guide_results(self):
        pal_res = call("palettes", {})
        self.assertEqual(len(pal_res.structured_content["palettes"]), len(PALETTES))
        guide_res = call("guide", {"topic": "workflow"})
        self.assertEqual(guide_res.content[0].text, GUIDES["workflow"])
        self.assertIn("frames/", GUIDES["workflow"])
        self.assertFalse(guide_res.is_error)

    def test_skill_markdown_files_back_guide_topics(self):
        files = skill_files()
        self.assertTrue(files["SKILL.md"].startswith("---\nname: pixel-art\n"))
        self.assertIn(GUIDES["workflow"], files["SKILL.md"])
        for topic in GUIDE_TOPICS:
            if topic == "workflow":
                continue
            self.assertEqual(files[f"references/{topic}.md"].strip(), GUIDES[topic])

    def test_skill_lists_and_reads_shared_guide_data(self):
        async def run():
            async with Client(mcp, extensions=[SkillsClientExtension()]) as client:
                entries = await client.list_skills()
                skill_md = await client.read_resource(f"skill://{SKILL_NAME}/SKILL.md")
                anim_md = await client.read_resource(
                    f"skill://{SKILL_NAME}/references/animation.md"
                )
                palettes_md = await client.read_resource(
                    f"skill://{SKILL_NAME}/references/palettes.md"
                )
                return entries, skill_md, anim_md, palettes_md

        entries, skill_md, anim_md, palettes_md = asyncio.run(run())
        uris = [entry.uri for entry in entries]
        self.assertIn(f"skill://{SKILL_NAME}/SKILL.md", uris)
        self.assertIn("name: pixel-art", skill_md[0].text)
        self.assertIn(GUIDES["workflow"].strip(), skill_md[0].text)
        self.assertIn(GUIDES["animation"].strip(), anim_md[0].text)
        for palette in PALETTES.values():
            self.assertIn(palette["colors"][0], palettes_md[0].text)


if __name__ == "__main__":
    unittest.main()
