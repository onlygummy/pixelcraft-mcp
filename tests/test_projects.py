"""Single-file project lifecycle and loose-file compatibility through MCP."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from zipfile import ZipFile

from PIL import Image, ImageDraw, ImageSequence
from test_server import call

from pixelcraft_mcp.projects import read_animation, read_project, write_project


class PixelcraftProjectTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.path = self.folder / "hero.pixelcraft"

    def test_create_edit_animate_and_export_a_single_project(self):
        path = str(self.path)
        rendered = call("render_sprite", {"name": str(self.folder / "hero"), "recipe": {}})
        self.assertEqual(rendered.structured_content["canvas"], path)
        call(
            "batch",
            {
                "path": path,
                "operations": [
                    {
                        "op": "draw_shape",
                        "params": {"shape": "rect", "x": 0, "y": 0, "width": 1, "height": 1},
                    },
                ],
            },
        )
        manifest, master = read_project(self.path)
        self.assertEqual((manifest.recipe or {})["material"], "iron")
        self.assertEqual(master.getpixel((0, 0)), (0, 0, 0, 255))

        call(
            "define_rig",
            {
                "source": path,
                "parts": [
                    {"name": "body", "x": 0, "y": 0, "width": 16, "height": 16},
                ],
                "preview": False,
            },
        )
        animation = call("render_motion", {"project": path, "motion": "bob", "duration_ms": 130})
        self.assertEqual(animation.structured_content["project"], path)
        self.assertEqual(animation.structured_content["frames"], 4)
        self.assertEqual(animation.structured_content["frame_paths"], [])
        self.assertEqual(list(self.folder.iterdir()), [self.path])
        frames, times = read_animation(self.path)
        self.assertEqual(times, [130] * 4)
        self.assertGreater(len({img.tobytes() for img in frames}), 1)

        inspected = call("inspect_canvas", {"path": path, "image": False})
        self.assertEqual(inspected.structured_content["project"]["frames"], 4)
        self.assertTrue(inspected.structured_content["project"]["has_rig"])
        self.assertEqual(call("view_frames", {"project": path}).structured_content["frames"], 4)
        self.assertEqual(call("check_loop", {"project": path}).structured_content["frames"], 4)

        png = call("export_png", {"path": path, "scale": 1}).structured_content
        with Image.open(png["exported"]) as exported:
            self.assertEqual(exported.convert("RGBA").tobytes(), master.tobytes())
        gif = call("export_gif", {"project": path}).structured_content
        with Image.open(gif["exported"]) as img:
            self.assertEqual(sum(1 for _ in ImageSequence.Iterator(img)), 4)
            self.assertEqual(img.info["duration"], 130)
        sheet = call("export_spritesheet", {"project": path, "columns": 2}).structured_content
        self.assertEqual((sheet["width"], sheet["height"]), (32, 32))
        self.assertEqual(
            {file.name for file in self.folder.iterdir()},
            {
                "hero.pixelcraft",
                "hero@1x.png",
                "hero@1x.gif",
                "hero_sheet.png",
            },
        )

        prior_manifest = read_project(self.path)[0]
        call("render_sprite", {"path": path, "recipe_path": path, "overwrite": True})
        new_manifest, new_master = read_project(self.path)
        self.assertEqual(new_master.getchannel("A").getpixel((0, 0)), 0)
        self.assertEqual(new_manifest, prior_manifest)
        self.assertEqual(new_manifest.durations_ms, [130] * 4)
        self.assertIsNotNone(new_manifest.rig)

    def test_import_migrates_master_recipe_rig_and_frames_without_removing_inputs(self):
        master = self.folder / "old_4x4.png"
        Image.new("RGBA", (4, 4), "red").save(master)
        rig = self.folder / "old_rig.json"
        call(
            "define_rig",
            {
                "source": str(master),
                "rig_path": str(rig),
                "parts": [
                    {"name": "body", "x": 0, "y": 0, "width": 4, "height": 4},
                ],
                "preview": False,
            },
        )
        recipe = self.folder / "old_recipe.json"
        recipe.write_text(json.dumps({"material": "wood"}), encoding="utf-8")
        files = [master, rig, recipe]
        prior = {file: file.read_bytes() for file in files}
        result = call(
            "import_project",
            {
                "source": str(master),
                "path": str(self.path),
                "recipe_path": str(recipe),
                "rig_path": str(rig),
                "frame_paths": [str(master), str(master)],
                "durations_ms": [70, 90],
            },
        )
        self.assertEqual(result.structured_content["frames"], 2)
        self.assertEqual({file: file.read_bytes() for file in files}, prior)
        manifest, img = read_project(self.path)
        self.assertEqual((manifest.recipe or {})["material"], "wood")
        self.assertIsNotNone(manifest.rig)
        self.assertNotIn("source", manifest.rig or {})
        self.assertEqual(manifest.durations_ms, [70, 90])
        self.assertEqual(img.getpixel((0, 0)), (255, 0, 0, 255))

    def test_slice_into_project_replaces_frames_only_on_request(self):
        path = str(self.path)
        call(
            "batch",
            {
                "path": path,
                "operations": [
                    {
                        "op": "create_canvas",
                        "params": {"width": 4, "height": 4, "background": "blue"},
                    },
                ],
            },
        )
        sheet = self.folder / "sheet.png"
        image = Image.new("RGBA", (8, 4), "red")
        ImageDraw.Draw(image).rectangle((4, 0, 7, 3), fill="green")
        image.save(sheet)
        args = {"project": path, "path": str(sheet), "frame_width": 4, "frame_height": 4}
        call("slice_spritesheet", args)
        before = self.path.read_bytes()
        denied = call("slice_spritesheet", args, raise_on_error=False)
        self.assertTrue(denied.is_error)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(read_project(self.path)[1].getpixel((0, 0)), (0, 0, 255, 255))
        self.assertEqual(read_animation(self.path)[0][1].getpixel((0, 0)), (0, 128, 0, 255))
        self.assertEqual(set(self.folder.iterdir()), {self.path, sheet})

    def test_failed_atomic_save_leaves_original_and_no_temp_file(self):
        path = str(self.path)
        call("render_sprite", {"path": path, "recipe": {}})
        before = self.path.read_bytes()
        with patch("pixelcraft_mcp.projects.Path.replace", side_effect=OSError("test failure")):
            reply = call(
                "render_sprite",
                {
                    "path": path,
                    "recipe": {"material": "gold"},
                    "overwrite": True,
                },
                raise_on_error=False,
            )
        self.assertTrue(reply.is_error)
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_archive_rejects_unexpected_members_without_extracting_them(self):
        with ZipFile(self.path, "w") as archive:
            archive.writestr("project.json", '{"version": 1}')
            archive.writestr("canvas.png", b"invalid")
            archive.writestr("../escaped.txt", "unexpected")
        result = call("inspect_canvas", {"path": str(self.path)}, raise_on_error=False)
        self.assertTrue(result.is_error)
        self.assertIn("unknown members", result.content[0].text)
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_project_preview_rejects_too_many_frames_before_decoding(self):
        image = Image.new("RGBA", (64, 64), "red")
        write_project(self.path, canvas=image, frames=[image] * 256, durations_ms=[100] * 256)
        with patch("pixelcraft_mcp.projects._decode") as decode:
            response = call(
                "view_frames",
                {
                    "project": str(self.path),
                    "scale": 32,
                },
                raise_on_error=False,
            )
        self.assertTrue(response.is_error)
        self.assertIn("64 frames", response.content[0].text)
        decode.assert_not_called()
        with patch("pixelcraft_mcp.exporting.upscaled") as upscale:
            response = call(
                "export_gif",
                {
                    "project": str(self.path),
                    "scale": 32,
                },
                raise_on_error=False,
            )
        self.assertTrue(response.is_error)
        self.assertIn("pixel budget", response.content[0].text)
        upscale.assert_not_called()
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_large_animation_previews_and_exports_fail_before_upscaling(self):
        image = Image.new("RGBA", (64, 64), "red")
        write_project(self.path, canvas=image, frames=[image] * 64, durations_ms=[100] * 64)
        cases = [
            (
                "view_frames",
                {"project": str(self.path), "scale": 32},
                "pixelcraft_mcp.preview.upscaled",
            ),
            (
                "export_gif",
                {"project": str(self.path), "scale": 32},
                "pixelcraft_mcp.exporting.upscaled",
            ),
        ]
        for name, args, mocked in cases:
            with self.subTest(tool=name), patch(mocked) as upscale:
                result = call(name, args, raise_on_error=False)
                self.assertTrue(result.is_error)
                self.assertIn("pixel budget", result.content[0].text)
                upscale.assert_not_called()
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_gif_ping_pong_keeps_stored_frame_order_and_durations(self):
        frames = [Image.new("RGBA", (4, 4), color) for color in ("red", "green", "blue")]
        write_project(self.path, canvas=frames[0], frames=frames, durations_ms=[70, 90, 130])
        response = call("export_gif", {"project": str(self.path), "ping_pong": True})
        self.assertEqual(response.structured_content["frames_played"], 4)
        with Image.open(response.structured_content["exported"]) as gif:
            sequence = [
                (frame.convert("RGBA").getpixel((0, 0)), frame.info["duration"])
                for frame in ImageSequence.Iterator(gif)
            ]
        self.assertEqual(
            sequence,
            [
                ((255, 0, 0, 255), 70),
                ((0, 128, 0, 255), 90),
                ((0, 0, 255, 255), 130),
                ((0, 128, 0, 255), 90),
            ],
        )

    def test_large_inline_export_fails_before_rendering_or_mutating_project(self):
        path = str(self.path)
        call("create_canvas", {"path": path, "width": 64, "height": 64, "background": "red"})
        call(
            "define_rig",
            {
                "source": path,
                "preview": False,
                "parts": [
                    {"name": "body", "x": 0, "y": 0, "width": 64, "height": 64},
                ],
            },
        )
        before = self.path.read_bytes()
        for kind in ("gif", "spritesheet"):
            with (
                self.subTest(kind=kind),
                patch("pixelcraft_mcp.tools.rig.rig.render_cycle") as render,
            ):
                response = call(
                    "render_motion",
                    {
                        "project": path,
                        "motion": "bob",
                        "frames": 32,
                        "export": kind,
                        "export_scale": 32,
                        "preview": False,
                    },
                    raise_on_error=False,
                )
                self.assertTrue(response.is_error)
                self.assertIn("pixel budget", response.content[0].text)
                render.assert_not_called()
        self.assertEqual(self.path.read_bytes(), before)
        self.assertEqual(list(self.folder.iterdir()), [self.path])

    def test_recreating_project_directly_or_in_batch_clears_old_assets(self):
        path = str(self.path)
        for batched in (False, True):
            with self.subTest(batched=batched):
                img = Image.new("RGBA", (16, 16), "red")
                write_project(
                    self.path,
                    canvas=img,
                    recipe={"material": "gold"},
                    rig={"parts": []},
                    frames=[img],
                    durations_ms=[100],
                    replace=True,
                )
                params = {"width": 8, "height": 8, "overwrite": True}
                if batched:
                    response = call(
                        "batch",
                        {
                            "path": path,
                            "operations": [
                                {"op": "create_canvas", "params": params},
                                {
                                    "op": "draw_shape",
                                    "params": {
                                        "shape": "rect",
                                        "x": 0,
                                        "y": 0,
                                        "width": 1,
                                        "height": 1,
                                    },
                                },
                            ],
                        },
                    )
                    self.assertEqual(response.structured_content["ok"], 2)
                else:
                    call("create_canvas", {"path": path, **params})
                manifest, master = read_project(self.path)
                self.assertEqual(master.size, (8, 8))
                self.assertEqual(master.getchannel("A").getpixel((0, 0)), 255 if batched else 0)
                self.assertIsNone(manifest.recipe)
                self.assertIsNone(manifest.rig)
                self.assertEqual(manifest.durations_ms, [])

    def test_alignment_uses_embedded_frames_without_writing(self):
        blank = Image.new("RGBA", (4, 4))
        first = blank.copy()
        second = blank.copy()
        first.putpixel((1, 2), (255, 0, 0, 255))
        second.putpixel((2, 0), (255, 0, 0, 255))
        write_project(
            self.path, canvas=first, frames=[blank, first, second], durations_ms=[100] * 3
        )
        before = self.path.read_bytes()
        response = call(
            "plan_frame_alignment",
            {
                "project": str(self.path),
                "anchor": "center",
            },
        ).structured_content
        self.assertEqual(response["project"], str(self.path))
        self.assertEqual([frame["frame_index"] for frame in response["frames"]], [0, 1, 2])
        self.assertIsNone(response["frames"][0]["dy"])
        self.assertEqual((response["frames"][2]["dx"], response["frames"][2]["dy"]), (-1, 2))
        self.assertEqual(self.path.read_bytes(), before)


if __name__ == "__main__":
    unittest.main()
