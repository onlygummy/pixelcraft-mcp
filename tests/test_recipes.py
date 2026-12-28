"""Recipe rendering through the public MCP workflow."""

import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image
from test_server import call, list_tools

from pixelcraft_mcp.projects import read_project


class SpriteRecipeTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))

    def test_recipe_round_trip_and_review_workflow(self):
        first = call(
            "render_sprite",
            {
                "name": str(self.folder / "gold sword"),
                "recipe": {
                    "material": "gold",
                },
                "preview": True,
            },
        )
        result = first.structured_content
        path = Path(result["canvas"])
        self.assertEqual(path.name, "gold_sword.pixelcraft")
        recipe = {
            "version": 1,
            "template": "sword",
            "blade": "straight",
            "material": "gold",
            "light": "top_left",
        }
        self.assertEqual(result["recipe"], recipe)
        self.assertIn("review", result)
        self.assertEqual(first.content[1].type, "image")

        recipe_path = self.folder / "recipe.json"
        recipe_path.write_text(json.dumps(recipe), encoding="utf-8")
        repeat = self.folder / "repeat_16x16.png"
        call(
            "render_sprite", {"path": str(repeat), "recipe_path": str(recipe_path), "review": False}
        )
        with read_project(path)[1] as a, Image.open(repeat) as b:
            self.assertEqual(a.mode, "RGBA")
            self.assertEqual(a.size, (16, 16))
            self.assertEqual(a.tobytes(), b.tobytes())
        inspected = call("inspect_canvas", {"path": str(path), "image": False, "components": True})
        self.assertEqual(inspected.structured_content["components"]["count"], 1)
        exported = call("export_png", {"path": str(path), "scale": 4})
        with Image.open(exported.structured_content["exported"]) as img:
            self.assertEqual(img.size, (64, 64))

    def test_material_and_light_preserve_silhouette_but_blade_shape_changes_it(self):
        def pixels(name, **recipe):
            path = str(self.folder / f"{name}_16x16.png")
            call("render_sprite", {"path": path, "recipe": recipe, "review": False})
            with Image.open(path) as img:
                return img.tobytes(), img.getchannel("A").tobytes()

        original, alpha = pixels("iron")
        for kwargs in ({"material": "wood"}, {"material": "gold"}, {"light": "bottom_right"}):
            with self.subTest(kwargs=kwargs):
                alternate, alternate_alpha = pixels(next(iter(kwargs.values())), **kwargs)
                self.assertNotEqual(alternate, original)
                self.assertEqual(alternate_alpha, alpha)
        _, broad_alpha = pixels("broad", blade="broad")
        self.assertNotEqual(broad_alpha, alpha)

    def test_rejects_bad_recipes_without_writing_and_protects_existing_output(self):
        path = self.folder / "sword_16x16.png"
        filename = str(path)
        source = self.folder / "broken.json"
        source.write_text("{", encoding="utf-8")
        for params in (
            {},
            {"recipe": {}, "recipe_path": str(source)},
            {"recipe": {"version": 2}},
            {"recipe": {"unknown": "foo"}},
            {"recipe_path": str(source)},
        ):
            with self.subTest(params=params):
                error = call("render_sprite", {"path": filename, **params}, raise_on_error=False)
                self.assertTrue(error.is_error)
                self.assertFalse(path.exists())

        call("render_sprite", {"path": filename, "recipe": {}})
        original = path.read_bytes()
        error = call(
            "render_sprite",
            {"path": filename, "recipe": {"material": "wood"}},
            raise_on_error=False,
        )
        self.assertTrue(error.is_error)
        self.assertEqual(path.read_bytes(), original)
        call("render_sprite", {"path": filename, "recipe": {"material": "wood"}, "overwrite": True})
        self.assertNotEqual(path.read_bytes(), original)

    def test_recommended_render_and_inspection_are_listed(self):
        names = {tool.name for tool in list_tools()}
        self.assertTrue({"render_sprite", "inspect_canvas", "batch", "export_png"} <= names)
        self.assertTrue({"view_canvas", "canvas_info"}.isdisjoint(names))


if __name__ == "__main__":
    unittest.main()
