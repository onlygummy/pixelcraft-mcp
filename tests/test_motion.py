"""Loop metrics: transition deltas, ground shift, and seam verdicts.

Run: python -m unittest
"""

import unittest

from PIL import Image, ImageDraw

from pixelcraft_mcp.core.motion import changed_pixels, loop_metrics

RED = (200, 40, 40, 255)
BLUE = (40, 60, 200, 255)


def block(x, y=0, color=RED):
    """8x8 frame with a 2x2 block whose top-left sits at (x, y)."""
    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    ImageDraw.Draw(img).rectangle([x, y, x + 1, y + 1], fill=color)
    return img


def metrics(frames):
    labels = [f"f{i:02d}.png" for i in range(len(frames))]
    return loop_metrics(frames, labels)


class DeltaTest(unittest.TestCase):
    def test_changed_pixels_counts_any_channel_difference(self):
        a = block(0)
        b = block(0, color=BLUE)  # same alpha, different RGB
        self.assertEqual(changed_pixels(a, b), 4)
        self.assertEqual(changed_pixels(a, a), 0)

    def test_ground_shift_tracks_lowest_opaque_row(self):
        report = metrics([block(0, 0), block(0, 1)])
        self.assertEqual(report["transitions"][0]["ground_shift"], 1)

    def test_empty_frame_has_no_ground_shift(self):
        empty = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
        report = metrics([block(0), empty])
        self.assertIsNone(report["transitions"][0]["ground_shift"])


class SeamTest(unittest.TestCase):
    def test_even_move_is_clean(self):
        report = metrics([block(0), block(1), block(0), block(1)])
        self.assertEqual(report["seam"]["verdict"], "clean")
        self.assertEqual(len(report["transitions"]), 4)
        self.assertTrue(report["transitions"][-1]["seam"])
        self.assertEqual(report["duplicate_frames"], [])

    def test_large_seam_jump_is_flagged(self):
        report = metrics([block(0), block(1), block(2)])
        self.assertEqual(report["seam"]["verdict"], "jump")
        self.assertGreater(report["seam"]["changed_pixels"], report["seam"]["max_interior"])
        self.assertTrue(any("seam jumps" in issue for issue in report["issues"]))

    def test_last_frame_matching_first_is_duplicate(self):
        report = metrics([block(0), block(2), block(0)])
        self.assertEqual(report["seam"]["verdict"], "duplicate")
        self.assertIn("f02.png == f00.png", report["duplicate_frames"])

    def test_all_identical_frames_are_static(self):
        report = metrics([block(0), block(0), block(0)])
        self.assertEqual(report["seam"]["verdict"], "static")

    def test_interior_hold_is_reported_but_seam_still_clean(self):
        report = metrics([block(0), block(0), block(1)])
        self.assertEqual(report["seam"]["verdict"], "clean")
        self.assertIn("f00.png == f01.png", report["duplicate_frames"])
        self.assertTrue(any("adjacent frame pair" in issue for issue in report["issues"]))


if __name__ == "__main__":
    unittest.main()
