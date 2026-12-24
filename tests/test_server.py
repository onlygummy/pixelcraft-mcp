"""Server layer: tool surface, previews, batch dispatch, and exports.

Runs through an in-memory FastMCP client, so it exercises the same tool schema
and content blocks an MCP client sees. Run: python -m unittest discover -s tests
"""
import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from fastmcp import Client
from PIL import Image

from pixelcraft_mcp.server import mcp

EXPECTED_TOOL_COUNT = 39
EXPECTED_OUTPUT_SCHEMA_TOOLS = 11


def list_tools():
    async def run():
        async with Client(mcp) as client:
            return await client.list_tools()

    return asyncio.run(run())


def call(name, params):
    async def run():
        async with Client(mcp) as client:
            return await client.call_tool(name, {"params": params})

    return asyncio.run(run())


class ToolSurfaceTest(unittest.TestCase):
    def test_registers_all_tools(self):
        tools = list_tools()
        names = {t.name for t in tools}
        self.assertEqual(len(tools), EXPECTED_TOOL_COUNT)
        for name in ("create_canvas", "batch", "render_motion", "guide"):
            self.assertIn(name, names)

    def test_every_tool_has_description_and_params_schema(self):
        for tool in list_tools():
            self.assertTrue(tool.description and tool.description.strip(), tool.name)
            props = tool.input_schema.get("properties", {})
            self.assertIn("params", props, tool.name)

    def test_output_schema_count(self):
        with_schema = [t.name for t in list_tools() if t.output_schema]
        self.assertEqual(len(with_schema), EXPECTED_OUTPUT_SCHEMA_TOOLS)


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
        self.assertTrue(self.canvas.exists())

    def test_preview_diff_returns_cropped_image(self):
        call("create_canvas", {"path": str(self.canvas), "width": 32, "height": 32})
        res = call("draw_rect", {
            "path": str(self.canvas), "x": 1, "y": 1, "width": 4, "height": 4,
            "color": "crimson", "preview": True, "preview_diff": True,
        })
        kinds = [type(item).__name__ for item in res.content]
        self.assertEqual(kinds, ["TextContent", "ImageContent"])
        payload = json.loads(res.content[0].text)
        self.assertIn("changed region", payload["preview"])

    def test_missing_canvas_returns_error_text(self):
        res = call("canvas_info", {"path": str(self.dir / "nope.png")})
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
        res = call("batch", {
            "path": str(self.canvas),
            "operations": [
                {"op": "draw_rect", "params": {
                    "x": 0, "y": 0, "width": 4, "height": 4, "color": "#ff0000"}},
                {"op": "replace_color", "params": {"find": "#ff0000", "replace": "#00ff00"}},
            ],
        })
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["ok"], 2)
        self.assertEqual(payload["pixels_changed"], 16)
        info = json.loads(call("canvas_info", {"path": str(self.canvas)}).content[0].text)
        counts = {item["color"]: item["count"] for item in info["top_colors"]}
        self.assertEqual(counts.get("#00ff00"), 16)

    def test_batch_reports_a_failing_operation(self):
        res = call("batch", {
            "path": str(self.canvas),
            "operations": [
                {"op": "draw_rect", "params": {
                    "x": 0, "y": 0, "width": 2, "height": 2, "color": "#ff0000"}},
                {"op": "replace_color", "params": {"find": "#123456", "replace": "#00ff00"}},
            ],
        })
        payload = json.loads(res.content[0].text)
        self.assertEqual(payload["ok"], 1)
        self.assertEqual(len(payload["failed"]), 1)
        self.assertIn("no pixels of color", payload["failed"][0])

    def test_batch_rejects_unknown_operation(self):
        res = call("batch", {
            "path": str(self.canvas),
            "operations": [{"op": "teleport", "params": {}}],
        })
        self.assertTrue(res.content[0].text.startswith("Error: unknown operation"))

    def test_export_png_upscales_nearest(self):
        out = self.dir / "sprite@4x.png"
        call("draw_pixels", {"path": str(self.canvas), "pixels": [
            {"x": 0, "y": 0, "color": "#ff0000"}, {"x": 1, "y": 0, "color": "#0000ff"}]})
        res = call("export_png", {"path": str(self.canvas), "out_path": str(out), "scale": 4})
        payload = json.loads(res.content[0].text)
        self.assertEqual((payload["width"], payload["height"]), (32, 32))
        with Image.open(out) as img:
            self.assertEqual(img.size, (32, 32))
            self.assertEqual(img.getpixel((0, 0))[:3], (255, 0, 0))
            self.assertEqual(img.getpixel((7, 0))[:3], (0, 0, 255))


if __name__ == "__main__":
    unittest.main()
