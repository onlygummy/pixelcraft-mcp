"""Craft layer: form shading and lint. Run: python -m unittest"""

import unittest
from typing import cast

from PIL import Image, ImageDraw

from pixelcraft_mcp.core.color import RGBA, darken_for_outline, outline_color
from pixelcraft_mcp.core.lint import lint, outline_stats
from pixelcraft_mcp.core.shading import _resolve_form_ramp, shade_form, shade_sphere
from pixelcraft_mcp.imageops import load_pixels

BASE = (194, 46, 46, 255)


def disc(size=32):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    ImageDraw.Draw(img).ellipse([2, 2, size - 3, size - 3], fill=BASE)
    return img


def shade(mode, light="top_left"):
    img = disc()
    px = load_pixels(img)
    mask = {(x, y) for x in range(img.width) for y in range(img.height) if px[x, y][3]}
    ramp, base_idx = _resolve_form_ramp(BASE, None)
    fn = {"sphere": shade_sphere, "form": shade_form}[mode]
    fn(img, mask, ramp, light, base_idx)
    return img, mask


def luma(c):
    return 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2]


class ShadingTest(unittest.TestCase):
    def test_base_color_dominates(self):
        for mode in ("sphere", "form"):
            img, mask = shade(mode)
            counts: dict[RGBA, int] = {}
            for p in mask:
                c = load_pixels(img)[p]
                counts[c] = counts.get(c, 0) + 1
            top = max(counts, key=lambda color: counts[color])
            self.assertEqual(top[:3], BASE[:3], mode)
            self.assertLess(counts[top] / len(mask), 0.65, mode)

    def test_light_side_is_brighter(self):
        for mode in ("sphere", "form"):
            img, mask = shade(mode, "top_left")
            lit = [luma(img.getpixel(p)) for p in mask if p[0] + p[1] < 26]
            dark = [luma(img.getpixel(p)) for p in mask if p[0] + p[1] > 36]
            self.assertGreater(sum(lit) / len(lit), sum(dark) / len(dark), mode)

    def test_no_orphan_pixels(self):
        img, mask = shade("form")
        for x, y in mask:
            c = img.getpixel((x, y))
            nbs = [q for q in ((x - 1, y), (x + 1, y), (x, y - 1), (x, y + 1)) if q in mask]
            if len(nbs) >= 2:
                self.assertTrue(any(img.getpixel(q) == c for q in nbs), (x, y))


class LintTest(unittest.TestCase):
    def flat(self):
        img = Image.new("RGBA", (16, 16), (60, 90, 160, 255))
        return img

    def test_near_duplicates_merge(self):
        img = self.flat()
        ImageDraw.Draw(img).rectangle([0, 0, 7, 15], fill=(62, 91, 158, 255))
        rep = lint(img, fix=True)
        self.assertEqual(rep["near_duplicates"], 1)
        self.assertEqual(len(img.getcolors()), 1)

    def test_fix_reports_post_merge_color_count(self):
        img = self.flat()
        ImageDraw.Draw(img).rectangle([0, 0, 7, 15], fill=(62, 91, 158, 255))
        rep = lint(img, max_colors=1, fix=True)
        self.assertEqual(rep["fixed"], {"merged_colors": 1, "strays_cleaned": 0})
        self.assertEqual(rep["colors"], 1)
        issues = cast(list[str], rep["issues"])
        self.assertFalse(any("budget" in issue for issue in issues))
        self.assertEqual(rep["score"], 97)
        # A cleaned stray that was the only pixel of its color must not stay
        # in the reported count after the fix.
        stray = self.flat()
        stray.putpixel((4, 4), (80, 108, 180, 255))
        rep = lint(stray, max_colors=1, fix=True)
        self.assertEqual(rep["fixed"], {"merged_colors": 0, "strays_cleaned": 1})
        self.assertEqual(rep["colors"], 1)
        issues = cast(list[str], rep["issues"])
        self.assertFalse(any("budget" in issue for issue in issues))
        self.assertEqual(rep["score"], 98)

    def test_low_contrast_speck_is_cleaned_glint_is_kept(self):
        img = self.flat()
        img.putpixel((4, 4), (80, 108, 180, 255))  # noise: visible, but only just
        img.putpixel((11, 11), (255, 255, 255, 255))  # deliberate glint
        rep = lint(img, fix=True)
        self.assertEqual(rep["strays"], 1)
        self.assertEqual(img.getpixel((4, 4)), (60, 90, 160, 255))
        self.assertEqual(img.getpixel((11, 11)), (255, 255, 255, 255))

    def test_dither_is_not_noise(self):
        img = self.flat()
        for y in range(0, 16, 4):
            for x in range(0, 16, 4):
                img.putpixel((x, y), (80, 110, 175, 255))
        self.assertEqual(lint(img)["strays"], 0)

    def test_outline_color_reuses_palette(self):
        want = darken_for_outline(BASE[:3])
        near = (want[0] + 3, want[1] + 2, want[2])
        self.assertEqual(outline_color(BASE[:3], [near]), near)
        self.assertEqual(outline_color(BASE[:3], [(250, 250, 250)]), want)

    def test_spaa_blends_are_not_palette_colors_or_rewritten(self):
        img = self.flat()
        blend = (62, 91, 158, 128)  # SPAA blend close to the base color
        img.putpixel((4, 4), blend)
        rep = lint(img, fix=True)
        self.assertEqual(rep["colors"], 1)
        self.assertEqual(rep["near_duplicates"], 0)
        self.assertEqual(img.getpixel((4, 4)), blend)

    def test_partial_alpha_outside_does_not_fake_half_outline(self):
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        ImageDraw.Draw(img).rectangle(
            [2, 2, 13, 13], fill=(180, 120, 90, 255), outline=(40, 30, 40, 255)
        )
        before, _ = outline_stats(img)
        self.assertIsNotNone(before)
        self.assertGreaterEqual(before if before is not None else 0.0, 0.9)
        # SPAA elbows outside the opaque outline carry partial alpha.
        for x, y in ((1, 1), (14, 1), (1, 14), (14, 14), (7, 1), (8, 1)):
            img.putpixel((x, y), (120, 100, 120, 128))
        after, _ = outline_stats(img)
        self.assertIsNotNone(after)
        self.assertGreaterEqual(after if after is not None else 0.0, 0.9)
        rep = lint(img)
        self.assertEqual(rep["score"], 100)
        issues = cast(list[str], rep["issues"])
        self.assertFalse(any("outline covers" in issue for issue in issues))

    def test_pointy_outline_tip_counts_as_covered(self):
        img = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
        px = load_pixels(img)
        for x, y in ((7, 3), (8, 3), (7, 4), (8, 4)):
            px[x, y] = (233, 69, 96, 255)
        ring = ((7, 2), (8, 2), (6, 3), (6, 4), (9, 3), (9, 4), (7, 5), (8, 5))
        for x, y in ring:
            px[x, y] = (93, 0, 71, 255)
        coverage, edge = outline_stats(img)
        self.assertEqual(edge, len(ring))
        self.assertEqual(coverage, 1.0)


if __name__ == "__main__":
    unittest.main()
