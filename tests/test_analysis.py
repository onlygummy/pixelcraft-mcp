"""Exercise pixel calculations through the MCP server with known PNGs."""

import base64
import tempfile
import unittest
from collections import Counter
from io import BytesIO
from pathlib import Path
from random import Random
from unittest.mock import patch

from PIL import Image
from test_server import call, call_args

from pixelcraft_mcp.core.analysis import edge_contrast
from pixelcraft_mcp.core.color import _luma, color_hex


class PixelAnalysisTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def png(self, name, size, pixels):
        path = self.folder / (name + ".png")
        img = Image.new("RGBA", size)
        for xy, color in pixels.items():
            img.putpixel(xy, color)
        img.save(path)
        return str(path)

    def test_components_and_gutter_regions(self):
        red = (255, 0, 0, 255)
        faint = (255, 0, 0, 10)
        path = self.png(
            "sheet",
            (7, 6),
            {
                (1, 0): red,
                (1, 1): red,
                (2, 1): red,
                (4, 1): red,
                (5, 1): red,
                (3, 2): faint,
                (0, 4): red,
                (1, 5): red,
            },
        )
        result = call(
            "inspect_canvas",
            {
                "path": path,
                "image": False,
                "components": True,
                "sheet_regions": True,
                "alpha_min": 128,
                "detail_limit": 3,
            },
        ).structured_content
        components = result["components"]
        self.assertEqual(components["bounds"], {"x": 0, "y": 0, "width": 6, "height": 6})
        self.assertEqual(
            (components["count"], components["single_pixels"], components["pixels"]), (4, 2, 7)
        )
        self.assertEqual([item["pixels"] for item in components["largest"]], [3, 2, 1])
        self.assertEqual(
            result["sheet_regions"],
            {
                "count": 3,
                "regions": [
                    {"x": 1, "y": 0, "width": 2, "height": 2},
                    {"x": 4, "y": 1, "width": 2, "height": 1},
                    {"x": 0, "y": 4, "width": 2, "height": 2},
                ],
            },
        )
        blank = self.png("blank", (4, 4), {})
        empty = call(
            "inspect_canvas",
            {"path": blank, "image": False, "components": True, "sheet_regions": True},
        ).structured_content
        self.assertIsNone(empty["components"]["bounds"])
        self.assertEqual(empty["sheet_regions"], {"count": 0, "regions": []})

    def test_compare_classifies_edits_and_ignores_hidden_rgb(self):
        red, blue = (255, 0, 0, 255), (0, 0, 255, 255)
        before = self.png("before", (6, 4), {(1, 1): red, (2, 1): red, (5, 3): (1, 2, 3, 0)})
        after = self.png("after", (6, 4), {(1, 1): blue, (4, 2): red})
        expected = {"x": 1, "y": 1, "width": 2, "height": 1}
        report = call(
            "compare_canvas",
            {
                "before": before,
                "after": after,
                "expected_region": expected,
                "sample_limit": 2,
            },
        ).structured_content
        self.assertEqual(report["bounds"], {"x": 1, "y": 1, "width": 4, "height": 2})
        self.assertEqual(
            [report[key] for key in ("changed", "added", "removed", "modified", "outside_region")],
            [3, 1, 1, 1, 1],
        )
        self.assertEqual([sample["kind"] for sample in report["samples"]], ["modified", "removed"])
        unchanged = call("compare_canvas", {"before": after, "after": after}).structured_content
        self.assertIsNone(unchanged["bounds"])

    def test_alignment_targets_skip_blank_frames_and_count_clipped_pixels(self):
        red, faint = (255, 0, 0, 255), (255, 0, 0, 10)
        blank = self.png("blank", (4, 4), {})
        first = self.png("first", (4, 4), {(1, 2): red, (2, 2): red})
        second = self.png("second", (4, 4), {(2, 0): red, (3, 0): red, (0, 3): faint})
        frames = [blank, first, second]
        original = [Path(path).read_bytes() for path in frames]
        result = call(
            "plan_frame_alignment",
            {
                "frame_paths": frames,
                "anchor": "center",
                "alpha_min": 128,
            },
        ).structured_content
        self.assertEqual((result["target_x"], result["target_y"]), (1, 2))
        self.assertIsNone(result["frames"][0]["dx"])
        self.assertEqual(
            [result["frames"][2][k] for k in ("dx", "dy", "clipped_pixels")], [-1, 2, 1]
        )
        ground = call(
            "plan_frame_alignment", {"frame_paths": frames, "target_y": 0}
        ).structured_content
        self.assertIsNone(ground["target_x"])
        self.assertEqual((ground["frames"][1]["dx"], ground["frames"][1]["dy"]), (0, -2))
        self.assertEqual([Path(path).read_bytes() for path in frames], original)

    def test_contrast_seams_symmetry_and_tile_preview(self):
        dark, light = (64, 64, 64, 255), (68, 68, 68, 255)
        path = self.png(
            "tile",
            (3, 3),
            {
                (0, 0): dark,
                (1, 0): light,
                (2, 0): dark,
                (0, 1): light,
                (2, 1): dark,
                (0, 2): dark,
                (1, 2): light,
                (2, 2): dark,
            },
        )
        result = call(
            "inspect_canvas",
            {
                "path": path,
                "edge_contrast": True,
                "tile_preview": True,
                "symmetry_axis": "vertical",
            },
        )
        data = result.structured_content
        self.assertEqual(data["edge_contrast"]["contacts"], 6)
        self.assertEqual(data["edge_contrast"]["weakest"][0]["luma_gap"], 4)
        self.assertEqual(data["tile_seams"]["left_right"], {"count": 1, "offsets": [1]})
        self.assertEqual(data["tile_seams"]["top_bottom"]["count"], 0)
        self.assertEqual(data["symmetry"]["samples"], [[0, 1, 2, 1]])
        with Image.open(BytesIO(base64.b64decode(result.content[1].data))) as preview:
            scale = data["scale"]
            self.assertEqual(preview.size, (9 * scale, 9 * scale))
            self.assertEqual(preview.getpixel((3 * scale, 0)), dark)
        horizontal = call(
            "inspect_canvas",
            {
                "path": path,
                "image": False,
                "tile_preview": True,
                "symmetry_axis": "horizontal",
            },
        )
        self.assertEqual(horizontal.structured_content["symmetry"]["different"], 0)
        self.assertEqual([item.type for item in horizontal.content], ["text"])

    def test_analysis_size_is_checked_before_palette_scan(self):
        path = self.png("oversize", (1025, 1), {})
        with patch("pixelcraft_mcp.tools.inspection.color_counts") as count:
            result = call(
                "inspect_canvas", {"path": path, "components": True}, raise_on_error=False
            )
        count.assert_not_called()
        self.assertTrue(result.is_error)
        self.assertIn("1024x1024", result.content[0].text)
        legacy = call("inspect_canvas", {"path": path, "image": False})
        self.assertEqual(legacy.structured_content["width"], 1025)

    def test_analysis_tools_are_searchable_and_callable_through_proxy(self):
        path = self.png("proxy", (4, 4), {(1, 1): (0, 0, 0, 255)})
        cases = [
            (
                "inspect_canvas",
                "inspect connected components sprite sheet regions tile seams",
                {"path": path, "image": False, "components": True},
                '"components"',
            ),
            (
                "compare_canvas",
                "compare changed pixels before after",
                {"before": path, "after": path},
                '"changed": 0',
            ),
            (
                "plan_frame_alignment",
                "align sprite frames to ground with dx dy",
                {"frame_paths": [path]},
                '"target_y": 1',
            ),
        ]
        for tool, query, params, expected in cases:
            with self.subTest(tool=tool):
                found = call_args("search_tools", {"query": query})
                self.assertIn(f"### {tool}", found.content[0].text)
                result = call_args("call_tool", {"name": tool, "arguments": {"params": params}})
                self.assertFalse(result.is_error)
                self.assertIn(expected, result.content[0].text)

    def test_edge_contrast_preserves_pair_order_counts_and_first_example(self):
        rng = Random(21)
        palette = [
            (0, 0, 0, 0),
            (12, 12, 12, 80),
            (0, 50, 0, 255),
            (31, 31, 31, 255),
            (75, 0, 0, 255),
            (250, 250, 240, 255),
        ]
        img = Image.new("RGBA", (17, 13))
        pixels = [rng.choice(palette) for _ in range(img.width * img.height)]
        img.putdata(pixels)
        counts = Counter()
        examples = {}
        for y in range(img.height):
            for x in range(img.width):
                a = pixels[y * img.width + x]
                for nx, ny in ((x + 1, y), (x, y + 1)):
                    if nx >= img.width or ny >= img.height:
                        continue
                    b = pixels[ny * img.width + nx]
                    if a == b or a[3] != 255 or b[3] != 255:
                        continue
                    pair = tuple(sorted((a, b)))
                    counts[pair] += 1
                    examples.setdefault(pair, (x, y, nx, ny))
        ranked = sorted(
            (abs(_luma(a[:3]) - _luma(b[:3])), -count, (a, b)) for (a, b), count in counts.items()
        )
        self.assertEqual(
            edge_contrast(img, 3),
            {
                "contacts": counts.total(),
                "pair_count": len(counts),
                "weakest": [
                    {
                        "colors": [color_hex(color) for color in pair],
                        "luma_gap": round(gap, 2),
                        "contacts": -count,
                        "example": examples[pair],
                    }
                    for gap, count, pair in ranked[:3]
                ],
            },
        )


if __name__ == "__main__":
    unittest.main()
