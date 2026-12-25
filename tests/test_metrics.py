"""Style metrics: palette, ramp, hue shift, value bands, silhouette, outline.

Run: python -m unittest
"""

import unittest

from PIL import Image, ImageDraw

from pixelcraft_mcp.core.color import build_ramp, parse_color
from pixelcraft_mcp.core.metrics import style_report


def single_tone():
    return Image.new("RGBA", (16, 16), (60, 90, 160, 255))


class PaletteMetricsTest(unittest.TestCase):
    def test_single_tone_reads_flat(self):
        report = style_report(single_tone())
        self.assertEqual(report["colors"], 1)
        self.assertEqual(report["ramp"]["luma_range"], 0.0)
        self.assertTrue(any("flat" in tip for tip in report["tips"]))

    def test_near_duplicates_are_counted_and_tipped(self):
        img = single_tone()
        ImageDraw.Draw(img).rectangle([0, 0, 7, 15], fill=(62, 91, 158, 255))
        report = style_report(img)
        self.assertEqual(report["near_duplicate_pairs"], 1)
        self.assertTrue(any("near-duplicate" in tip for tip in report["tips"]))

    def test_spaa_blend_is_not_a_palette_color(self):
        img = single_tone()
        img.putpixel((0, 0), (62, 91, 158, 128))
        report = style_report(img)
        self.assertEqual(report["colors"], 1)
        self.assertEqual(report["near_duplicate_pairs"], 0)

    def test_over_budget_is_flagged(self):
        report = style_report(single_tone(), max_colors=2)
        self.assertFalse(report["over_budget"])
        img = Image.new("RGBA", (4, 4), (0, 0, 0, 255))
        ImageDraw.Draw(img).rectangle([0, 0, 0, 0], fill=(255, 0, 0, 255))
        ImageDraw.Draw(img).rectangle([1, 0, 1, 0], fill=(0, 255, 0, 255))
        ImageDraw.Draw(img).rectangle([2, 0, 2, 0], fill=(0, 0, 255, 255))
        self.assertTrue(style_report(img, max_colors=2)["over_budget"])


class RampAndHueTest(unittest.TestCase):
    def ramp_image(self, base: str = "#c22e2e"):
        ramp, _ = build_ramp(parse_color(base), 5, 18.0)
        img = Image.new("RGBA", (40, 8), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        for i, color in enumerate(ramp):
            draw.rectangle([i * 8, 0, i * 8 + 7, 7], fill=color)
        return img

    def test_built_ramp_shifts_warm_as_it_lightens(self):
        report = style_report(self.ramp_image())
        self.assertEqual(report["colors"], 5)
        self.assertGreaterEqual(report["hue"]["hue_shift_pairs"], 3)
        self.assertGreaterEqual(report["hue"]["warm_shift_percent"], 60.0)
        self.assertGreater(report["ramp"]["luma_range"], 100.0)

    def test_green_base_ramp_reads_warm_shifted(self):
        report = style_report(self.ramp_image("#2e8b57"))
        self.assertEqual(report["colors"], 5)
        self.assertGreaterEqual(report["hue"]["warm_shift_percent"], 60.0)

    def test_blue_base_ramp_reads_warm_shifted(self):
        report = style_report(self.ramp_image("#2e5bc2"))
        self.assertEqual(report["colors"], 5)
        self.assertGreaterEqual(report["hue"]["warm_shift_percent"], 60.0)

    def test_value_bands_sum_to_100(self):
        value = style_report(self.ramp_image())["value"]
        total = value["shadow_percent"] + value["mid_percent"] + value["highlight_percent"]
        self.assertAlmostEqual(total, 100.0, places=1)
        self.assertTrue(all(part > 0 for part in value.values()))


class SilhouetteAndOutlineTest(unittest.TestCase):
    def sprite(self):
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        draw.rectangle([2, 2, 13, 13], fill=(120, 170, 220, 255), outline=(20, 30, 50, 255))
        return img

    def test_outline_coverage_and_bbox(self):
        report = style_report(self.sprite())
        self.assertEqual(report["silhouette"]["bbox"], "2,2-13,13")
        self.assertLess(report["silhouette"]["opaque_percent"], 100.0)
        self.assertGreaterEqual(report["outline"]["coverage"], 0.9)
        self.assertGreater(report["outline"]["edge_pixels"], 0)

    def test_asymmetric_silhouette_scores_below_100(self):
        img = self.sprite()
        ImageDraw.Draw(img).rectangle([12, 10, 13, 13], fill=(0, 0, 0, 0))
        self.assertLess(style_report(img)["silhouette"]["symmetry_percent"], 100.0)

    def test_empty_canvas_is_handled(self):
        report = style_report(Image.new("RGBA", (4, 4), (0, 0, 0, 0)))
        self.assertEqual(report["colors"], 0)
        self.assertIsNone(report["silhouette"]["bbox"])
        self.assertEqual(report["dither_percent"], 0.0)


if __name__ == "__main__":
    unittest.main()
