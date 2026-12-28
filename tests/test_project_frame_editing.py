"""Embedded frame inspection, scoped drawing, and atomic alignment edits."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image, ImageSequence
from test_server import call

from pixelcraft_mcp.projects import read_animation, read_project_frames, write_project


class ProjectFrameEditingTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "hero.pixelcraft"
        self.master = Image.new("RGBA", (8, 8), "purple")
        self.frames = [self.frame((i, 7 - i)) for i in range(8)]
        self.durations = [70 + i * 10 for i in range(8)]
        write_project(
            self.path,
            canvas=self.master,
            recipe={"version": 1, "material": "gold"},
            rig={"parts": []},
            frames=self.frames,
            durations_ms=self.durations,
        )

    @staticmethod
    def frame(point):
        img = Image.new("RGBA", (8, 8))
        img.putpixel(point, (255, 0, 0, 255))
        return img

    def members(self):
        with ZipFile(self.path) as archive:
            return {name: archive.read(name) for name in archive.namelist()}

    def test_inspect_and_draw_on_one_frame_only(self):
        before = self.members()
        data = call(
            "inspect_canvas", {"path": str(self.path), "frame_index": 3, "image": False}
        ).structured_content
        self.assertEqual((data["frame_index"], data["duration_ms"]), (3, 100))
        self.assertEqual(data["top_colors"][1]["color"], "#ff0000")
        result = call(
            "batch",
            {
                "path": str(self.path),
                "frame_index": 3,
                "preview_diff": True,
                "operations": [
                    {"op": "shift_canvas", "params": {"dx": 0, "dy": -1}},
                    {
                        "op": "draw_shape",
                        "params": {
                            "shape": "rect",
                            "x": 1,
                            "y": 2,
                            "width": 1,
                            "height": 1,
                        },
                    },
                ],
            },
        )
        self.assertEqual(result.structured_content["pixels_changed"], 3)
        self.assertEqual(result.structured_content["frame_index"], 3)
        self.assertEqual(result.structured_content["duration_ms"], 100)
        self.assertTrue(any(item.type == "image" for item in result.content))
        after = self.members()
        self.assertEqual([key for key in before if after[key] != before[key]], ["frames/003.png"])
        frames, durations = read_animation(self.path)
        self.assertEqual(frames[3].getpixel((3, 3)), (255, 0, 0, 255))
        self.assertEqual(frames[3].getpixel((1, 2)), (0, 0, 0, 255))
        self.assertEqual(durations, self.durations)

    def test_alignment_plan_exports_from_one_project_without_losing_timings(self):
        # Exercise migration just like an existing user with loose frames.
        master = self.folder / "master.png"
        self.master.save(master)
        frame_paths = []
        for index, frame in enumerate(self.frames):
            path = self.folder / f"source_{index}.png"
            frame.save(path)
            frame_paths.append(str(path))
        destination = self.folder / "converted"
        project = destination / "hero.pixelcraft"
        call(
            "import_project",
            {
                "source": str(master),
                "path": str(project),
                "frame_paths": frame_paths,
                "durations_ms": self.durations,
            },
        )
        planned = call("plan_frame_alignment", {"project": str(project)}).structured_content
        self.assertEqual(planned["target_y"], 7)
        shifts = [
            {key: frame[key] for key in ("frame_index", "dx", "dy")}
            for frame in planned["frames"]
            if frame["dy"]
        ]
        backend = write_project
        with patch("pixelcraft_mcp.tools.batch.write_project", wraps=backend) as save:
            applied = call(
                "batch",
                {
                    "path": str(project),
                    "frame_shifts": shifts,
                    "project_revision": planned["project_revision"],
                },
            )
        save.assert_called_once()
        self.assertEqual(applied.structured_content["ok"], 7)
        self.assertTrue(
            all(not item["clipped_pixels"] for item in applied.structured_content["frame_shifts"])
        )
        self.assertEqual(list(destination.iterdir()), [project])
        checked = call("check_loop", {"project": str(project)}).structured_content
        self.assertTrue(all(not item["ground_shift"] for item in checked["loop"]["transitions"]))
        exported = call("export_gif", {"project": str(project)}).structured_content
        with Image.open(exported["exported"]) as gif:
            durations = [frame.info["duration"] for frame in ImageSequence.Iterator(gif)]
        self.assertEqual(durations, self.durations)
        self.assertEqual(
            {file.name for file in destination.iterdir()}, {"hero.pixelcraft", "hero@1x.gif"}
        )

    def test_clipping_or_bad_index_rejects_whole_plan_then_explicit_clipping_works(self):
        plan = call("plan_frame_alignment", {"project": str(self.path)}).structured_content
        before = self.path.read_bytes()
        for invalid_shift in (
            {"frame_index": 0, "dx": -1, "dy": 0},
            {"frame_index": 99, "dx": 0, "dy": 1},
            {"frame_index": 3, "dx": 0, "dy": 1},
        ):
            result = call(
                "batch",
                {
                    "path": str(self.path),
                    "project_revision": plan["project_revision"],
                    "frame_shifts": [
                        {"frame_index": 3, "dx": 1, "dy": 0},
                        invalid_shift,
                    ],
                },
                raise_on_error=False,
            )
            self.assertTrue(result.is_error)
            self.assertEqual(self.path.read_bytes(), before)
        explicit = call(
            "batch",
            {
                "path": str(self.path),
                "allow_clipping": True,
                "project_revision": plan["project_revision"],
                "frame_shifts": [{"frame_index": 0, "dx": -1, "dy": 0}],
            },
        ).structured_content
        self.assertEqual(explicit["frame_shifts"][0]["clipped_pixels"], 1)
        self.assertIsNone(read_animation(self.path)[0][0].getbbox())

    def test_frame_edits_disallow_exports_dimension_changes_and_other_destinations(self):
        before = self.path.read_bytes()
        export = self.folder / "hidden.png"
        rejected = call(
            "batch",
            {
                "path": str(self.path),
                "frame_index": 1,
                "operations": [
                    {"op": "export_png", "params": {"out_path": str(export)}},
                ],
            },
            raise_on_error=False,
        )
        self.assertTrue(rejected.is_error)
        self.assertFalse(export.exists())
        export_source = self.folder / "other.png"
        self.master.save(export_source)
        other_before = export_source.read_bytes()
        rejected = call(
            "batch",
            {
                "path": str(self.path),
                "frame_index": 1,
                "operations": [
                    {
                        "op": "copy_region",
                        "params": {
                            "x": 0,
                            "y": 0,
                            "width": 1,
                            "height": 1,
                            "dest_path": str(export_source),
                            "dest_x": 1,
                            "dest_y": 1,
                            "mode": "replace",
                        },
                    },
                ],
            },
        ).structured_content
        self.assertEqual(rejected["ok"], 0)
        self.assertIn("only the selected frame", rejected["failed"][0])
        self.assertEqual(export_source.read_bytes(), other_before)
        self.assertEqual(self.path.read_bytes(), before)
        rectangular = Image.new("RGBA", (8, 4), "blue")
        write_project(self.path, frames=[rectangular], durations_ms=[100])
        response = call(
            "batch",
            {
                "path": str(self.path),
                "frame_index": 0,
                "operations": [{"op": "transform_canvas", "params": {"operation": "rotate_90_cw"}}],
            },
        ).structured_content
        self.assertEqual(response["ok"], 0)
        self.assertIn("preserve frame dimensions", response["failed"][0])

    def test_alignment_rejects_a_plan_after_an_embedded_frame_is_edited(self):
        path = str(self.path)
        plan = call("plan_frame_alignment", {"project": path}).structured_content
        token = plan["project_revision"]
        frame = plan["frames"][3]
        shift = {key: frame[key] for key in ("frame_index", "dx", "dy")}
        call(
            "batch",
            {
                "path": path,
                "frame_index": 3,
                "operations": [{"op": "shift_canvas", "params": {"dx": 0, "dy": 1}}],
            },
        )
        before_apply = self.path.read_bytes()
        rejected = call(
            "batch",
            {
                "path": path,
                "project_revision": token,
                "frame_shifts": [shift],
            },
            raise_on_error=False,
        )
        self.assertTrue(rejected.is_error)
        self.assertIn("stale", rejected.content[0].text)
        self.assertEqual(self.path.read_bytes(), before_apply)

        new_plan = call("plan_frame_alignment", {"project": path}).structured_content
        self.assertNotEqual(new_plan["project_revision"], token)
        fresh = new_plan["frames"][3]
        fresh_shift = {key: fresh[key] for key in ("frame_index", "dx", "dy")}
        self.assertEqual(fresh["dy"], frame["dy"] - 1)
        args = {"path": path, "frame_shifts": [fresh_shift]}
        missing = call("batch", args, raise_on_error=False)
        self.assertTrue(missing.is_error)
        self.assertIn("requires project_revision", missing.content[0].text)
        self.assertEqual(self.path.read_bytes(), before_apply)

        args["project_revision"] = new_plan["project_revision"]
        accepted = call("batch", args).structured_content
        self.assertEqual(accepted["ok"], 1)
        saved = self.path.read_bytes()
        repeated = call("batch", args, raise_on_error=False)
        self.assertTrue(repeated.is_error)
        self.assertIn("stale", repeated.content[0].text)
        self.assertEqual(self.path.read_bytes(), saved)

    def test_stale_frame_revision_cannot_overwrite_newer_project(self):
        _, images, revision = read_project_frames(self.path, [0])
        write_project(self.path, frame_updates={0: self.frame((1, 1))})
        newer = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, "changed since"):
            write_project(self.path, frame_updates={0: images[0]}, expected_revision=revision)
        self.assertEqual(self.path.read_bytes(), newer)


if __name__ == "__main__":
    unittest.main()
