"""Rig layer: rotation, joints, and ground lock. Run: python -m unittest"""

import unittest

from PIL import Image, ImageDraw

from pixelcraft_mcp import rig
from pixelcraft_mcp.core.analysis import components, occupancy
from pixelcraft_mcp.core.motion import loop_metrics
from pixelcraft_mcp.core.recipes import render_sword_v1
from pixelcraft_mcp.imageops import load_mask_pixels

RED, BLUE, DARK = (200, 40, 40, 255), (40, 60, 200, 255), (20, 20, 30, 255)


def colors(img):
    return {
        img.getpixel((x, y))
        for x in range(img.width)
        for y in range(img.height)
        if img.getpixel((x, y))[3]
    }


def limb_sheet():
    """24x24: a 4x8 'thigh' at (0,0) and a 4x6 'shin' at (8,0)."""
    img = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, 3, 7], fill=RED)
    d.rectangle([0, 0, 0, 7], fill=DARK)
    d.rectangle([8, 0, 11, 5], fill=BLUE)
    return img


def limb_rig(**shin):
    return rig.normalize_rig(
        {
            "frame_width": 24,
            "frame_height": 24,
            "parts": [
                {"name": "leg", "x": 0, "y": 0, "width": 4, "height": 8, "at_x": 10, "at_y": 2},
                {"name": "shin", "x": 8, "y": 0, "width": 4, "height": 6, "parent": "leg", **shin},
            ],
        }
    )


class RotationTest(unittest.TestCase):
    def test_rotation_never_invents_colors(self):
        src = limb_sheet()
        for deg in (7, 23, 45, 61, 90, 133):
            frame = rig.compose_frame(src, limb_rig(), {"leg": {"angle": [[0, deg]]}}, 0.0)
            self.assertLessEqual(colors(frame), colors(src), f"new colors at {deg} degrees")

    def test_zero_angle_is_an_exact_stamp(self):
        src = limb_sheet()
        frame = rig.compose_frame(src, limb_rig(), {}, 0.0)
        self.assertEqual(frame.getpixel((10, 2)), DARK)
        self.assertEqual(frame.getpixel((13, 8)), RED)
        self.assertEqual(frame.getpixel((10, 9)), BLUE)  # shin joint shares the thigh's last row

    def test_shallow_sword_rotation_preserves_coverage_and_palette(self):
        src = render_sword_v1("straight", "iron", "top_left")
        sword = rig.normalize_rig(
            {
                "frame_width": 24,
                "frame_height": 24,
                "parts": [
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
            }
        )
        poses = {
            "blade": {
                "angle": [[0, 0], [0.25, 9], [0.5, 0], [0.75, -9]],
                "dy": [[0, 0], [0.25, -2], [0.5, 0], [0.75, 2]],
            }
        }
        frames = rig.render_cycle(src, sword, poses, 8)
        source = components(occupancy(src, 1), 1)
        for index, frame in enumerate(frames):
            with self.subTest(frame=index):
                silhouette = components(occupancy(frame, 1), 1)
                self.assertEqual(silhouette["pixels"], source["pixels"])
                self.assertEqual(silhouette["count"], 1)
                self.assertLessEqual(colors(frame), colors(src))
        # The on-axis and angled frames must differ even after translation is removed.
        self.assertNotEqual(
            frames[0].crop(frames[0].getbbox()).tobytes(),
            frames[2].crop(frames[2].getbbox()).tobytes(),
        )
        self.assertNotEqual(frames[2].getbbox(), frames[6].getbbox())

    def test_rotation_keeps_a_translucent_pixel_at_the_joint(self):
        src = Image.new("RGBA", (3, 3))
        ink = (200, 40, 40, 96)
        src.putpixel((1, 1), ink)
        sprite = rig.normalize_rig(
            {
                "frame_width": 7,
                "frame_height": 7,
                "parts": [
                    {
                        "name": "dot",
                        "x": 0,
                        "y": 0,
                        "width": 3,
                        "height": 3,
                        "at_x": 2,
                        "at_y": 2,
                        "pivot_x": 1,
                        "pivot_y": 1,
                    }
                ],
            }
        )
        for angle in (4.5, -9, 45, 90, -135):
            with self.subTest(angle=angle):
                frame = rig.compose_frame(src, sprite, {"dot": {"angle": [[0, angle]]}}, 0)
                self.assertEqual(frame.getbbox(), (3, 3, 4, 4))
                self.assertEqual(frame.getpixel((3, 3)), ink)

    def test_thin_and_complex_silhouettes_across_angles(self):
        # Diagonal edges need not stay 4-connected. These fixtures fit in the
        # frame and should keep their area, source colors, and 8-connectivity.
        patterns = {
            "thin": ("...#..",) * 7,
            "hook": (".#####", ".##...", ".##...", ".##...", ".##...", ".##...", ".####."),
            "ring": ("..###..", ".##.##.", "##...##", "#.....#", "##...##", ".##.##.", "..###.."),
            "cross": ("...#...", "...#...", "..###..", "#######", "..###..", "...#...", "...#..."),
        }
        angles = (-135, -90, -61, -45, -23, -7, 0, 7, 23, 45, 61, 90, 135, 180)
        for name, rows in patterns.items():
            src = Image.new("RGBA", (len(rows[0]), len(rows)))
            for y, row in enumerate(rows):
                for x, char in enumerate(row):
                    if char == "#":
                        src.putpixel((x, y), RED if (x + y) % 3 else (40, 90, 180, 128))
            sprite = rig.normalize_rig(
                {
                    "frame_width": 40,
                    "frame_height": 40,
                    "parts": [
                        {
                            "name": "shape",
                            "x": 0,
                            "y": 0,
                            "width": src.width,
                            "height": src.height,
                            "at_x": 16,
                            "at_y": 16,
                            "pivot_x": src.width // 2,
                            "pivot_y": src.height // 2,
                        }
                    ],
                }
            )
            occupied = sum(row.count("#") for row in rows)
            cache = {}
            for angle in angles:
                with self.subTest(shape=name, angle=angle):
                    pose = {"shape": {"angle": [[0, angle]]}}
                    frame = rig.compose_frame(src, sprite, pose, 0, cache)
                    fresh = rig.compose_frame(src, sprite, pose, 0)
                    self.assertEqual(frame.tobytes(), fresh.tobytes())
                    self.assertLessEqual(colors(frame), colors(src))
                    alpha = load_mask_pixels(frame.getchannel("A"))
                    pixels = {
                        (x, y)
                        for y in range(frame.height)
                        for x in range(frame.width)
                        if alpha[x, y]
                    }
                    self.assertEqual(len(pixels), occupied)
                    # Walk diagonal as well as cardinal neighbors to detect
                    # detached fragments without rejecting one-pixel diagonals.
                    pending = [pixels.pop()]
                    while pending:
                        x, y = pending.pop()
                        for dx in (-1, 0, 1):
                            for dy in (-1, 0, 1):
                                point = (x + dx, y + dy)
                                if point in pixels:
                                    pixels.remove(point)
                                    pending.append(point)
                    self.assertFalse(pixels, "rotation detached pixels from the silhouette")

    def test_positive_angle_swings_hanging_end_forward(self):
        src = limb_sheet()
        frame = rig.compose_frame(src, limb_rig(), {"leg": {"angle": [[0, 60]]}}, 0.0)
        xs = [x for x in range(24) for y in range(24) if frame.getpixel((x, y)) == BLUE]
        self.assertGreater(min(xs), 14, "the shin should ride the thigh forward (+x)")


class JointTest(unittest.TestCase):
    def test_child_snaps_to_parent_joint(self):
        r = rig.parts_by_name(limb_rig())
        self.assertEqual((r["shin"]["at_x"], r["shin"]["at_y"]), (10, 9))

    def test_explicit_placement_wins(self):
        r = rig.parts_by_name(limb_rig(at_x=1, at_y=1))
        self.assertEqual((r["shin"]["at_x"], r["shin"]["at_y"]), (1, 1))

    def test_bad_parents_are_reported(self):
        with self.assertRaisesRegex(ValueError, "not a part"):
            rig.normalize_rig(
                {
                    "parts": [
                        {"name": "a", "x": 0, "y": 0, "width": 1, "height": 1, "parent": "ghost"}
                    ]
                }
            )
        with self.assertRaisesRegex(ValueError, "Parent loop"):
            rig.normalize_rig(
                {
                    "parts": [
                        {"name": "a", "x": 0, "y": 0, "width": 1, "height": 1, "parent": "b"},
                        {"name": "b", "x": 0, "y": 0, "width": 1, "height": 1, "parent": "a"},
                    ]
                }
            )
        with self.assertRaisesRegex(ValueError, "outside"):
            rig.normalize_rig(
                {"parts": [{"name": "a", "x": 0, "y": 0, "width": 2, "height": 2, "pivot_x": 5}]}
            )


class MotionTest(unittest.TestCase):
    def test_ground_lock_keeps_the_floor(self):
        src = limb_sheet()
        frames = rig.render_cycle(
            src, limb_rig(), {"leg": {"angle": [[0, 30], [0.5, -30]]}}, 8, ground=True
        )
        floors = {rig._lowest_opaque_row(f) for f in frames}
        self.assertEqual(len(floors), 1)

    def test_renders_are_deterministic(self):
        src = limb_sheet()
        motion = rig.resolve_motion("walk", None)
        a = rig.render_cycle(src, limb_rig(), motion["parts"], 8, ground=True)
        b = rig.render_cycle(src, limb_rig(), motion["parts"], 8, ground=True)
        self.assertEqual([f.tobytes() for f in a], [f.tobytes() for f in b])

    def test_full_motion_object_round_trips(self):
        preset = {k: v for k, v in rig.MOTIONS["run"].items() if k != "notes"}
        m = rig.resolve_motion(None, preset)
        self.assertTrue(m["ground"])
        self.assertEqual(m["lift"], rig.MOTIONS["run"]["lift"])
        self.assertIn("leg_front", m["parts"])

    def test_angle_is_not_rounded(self):
        v = rig.evaluate_part({"a": {"angle": [[0, 0], [0.5, 10]]}}, "a", 0.1)
        self.assertNotEqual(v["angle"], round(v["angle"]))

    def test_rendered_cycle_closes_cleanly(self):
        src = limb_sheet()
        frames = rig.render_cycle(src, limb_rig(), {"leg": {"angle": [[0, 20], [0.5, -20]]}}, 8)
        report = loop_metrics(frames, [f"f{i:02d}.png" for i in range(8)])
        self.assertEqual(report["seam"]["verdict"], "clean")


if __name__ == "__main__":
    unittest.main()
