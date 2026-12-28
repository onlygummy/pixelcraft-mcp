"""Category-first discovery, pinned rendering, and bounded cache behavior."""

import json
import tempfile
import unittest
from itertools import product
from pathlib import Path
from unittest.mock import patch
from urllib.error import URLError

from PIL import Image
from test_server import call, call_args, registered_tools

from pixelcraft_mcp.core.analysis import components, occupancy
from pixelcraft_mcp.core.recipe_registry import RecipeRegistry, render_registry_recipe
from pixelcraft_mcp.core.recipes import render_sword_v1
from pixelcraft_mcp.projects import read_project
from pixelcraft_mcp.schemas.recipes import SpriteRecipe
from pixelcraft_mcp.schemas.registry import RegistryRecipe

ROOT = Path(__file__).resolve().parents[1] / "recipes"
REVISION = "a" * 40


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.env = self.enterContext(patch.dict("os.environ", {"PIXELCRAFT_RECIPE_DIR": str(ROOT)}))
        self.registry = RecipeRegistry(local_dir=ROOT)

    def test_category_first_search_and_reference(self):
        payload = call("search_recipes", {}).structured_content
        self.assertEqual(payload["recipes"], [])
        self.assertEqual(
            payload["categories"],
            [{"category": "human", "count": 2}, {"category": "sword", "count": 6}],
        )
        revision = payload["revision"]
        people = call("search_recipes", {"category": "human"}).structured_content
        self.assertEqual([r["id"] for r in people["recipes"]], ["human/female", "human/male"])
        self.assertNotIn("render", people["recipes"][0])
        self.assertEqual(people["styles"], [{"style": "chibi-pixel", "count": 2}])
        self.assertTrue(all(item["style"] == "chibi-pixel" for item in people["recipes"]))
        styled = call(
            "search_recipes", {"category": "human", "style": "chibi-pixel"}
        ).structured_content
        self.assertEqual(len(styled["recipes"]), 2)
        no_match = call(
            "search_recipes", {"category": "human", "style": "classic-pixel"}
        ).structured_content
        self.assertEqual(no_match["recipes"], [])
        swords = call("search_recipes", {"category": "sword", "query": "katana"}).structured_content
        self.assertEqual([r["id"] for r in swords["recipes"]], ["sword/katana"])
        result = call_args(
            "call_tool",
            {
                "name": "get_recipe",
                "arguments": {"params": {"id": "human/male", "revision": revision}},
            },
        )
        data = json.loads(result.content[0].text)
        self.assertEqual(data["revision"], revision)
        self.assertEqual(data["recipe"]["canvas"], {"width": 24, "height": 32})
        self.assertTrue(data["recipe"]["reference"])
        self.assertEqual(len(data["recipe"]["render"]["rows"]), 32)
        names = {tool.name for tool in registered_tools()}
        self.assertTrue({"search_recipes", "get_recipe", "render_sprite"} <= names)
        found = call_args("search_tools", {"query": "search sprite recipe categories"})
        self.assertIn("### search_recipes", found.content[0].text)

    def test_all_recipes_render_and_legacy_sword_pixels_match(self):
        rev, index = self.registry.snapshot()
        sword_images = set()
        people = set()
        for entry in index.recipes:
            with self.subTest(id=entry.id):
                _, recipe = self.registry.get(entry.id, rev)
                base, _ = render_registry_recipe(recipe, {})
                self.assertIsNotNone(base.getbbox())
                self.assertEqual(base.size, (entry.canvas.width, entry.canvas.height))
                if entry.category == "sword":
                    sword_images.add(base.tobytes())
                else:
                    people.add(base.tobytes())
                for options in product(*(param.options for param in recipe.parameters.values())):
                    params = dict(zip(recipe.parameters, options, strict=True))
                    rendered, _ = render_registry_recipe(recipe, params)
                    self.assertEqual(
                        rendered.getchannel("A").tobytes(), base.getchannel("A").tobytes()
                    )
                    if entry.id == "sword/straight":
                        legacy = SpriteRecipe.model_validate({"blade": "straight", **params})
                        expected = render_sword_v1(legacy.blade, legacy.material, legacy.light)
                        self.assertEqual(rendered.tobytes(), expected.tobytes())
                    if entry.id == "sword/broad":
                        legacy = SpriteRecipe.model_validate({"blade": "broad", **params})
                        expected = render_sword_v1(legacy.blade, legacy.material, legacy.light)
                        self.assertEqual(rendered.tobytes(), expected.tobytes())
        self.assertEqual(len(sword_images), 6)
        self.assertEqual(len(people), 2)

    def test_chibi_human_silhouettes_are_connected_and_have_clear_margins(self):
        for name in ("male", "female"):
            with self.subTest(name=name):
                _, definition = self.registry.get(f"human/{name}")
                sprite, _ = render_registry_recipe(definition, {})
                report = components(occupancy(sprite, 1), 1)
                self.assertEqual(report["count"], 1)
                self.assertEqual(report["single_pixels"], 0)
                self.assertEqual(sprite.size, (24, 32))
                self.assertEqual(sprite.getbbox(), (3, 1, 22, 31))

    def test_render_persists_pinned_selection_and_project_rerender(self):
        rev, _ = self.registry.snapshot()
        rendered = call(
            "render_sprite",
            {
                "recipe_id": "human/female",
                "registry_revision": rev,
                "parameters": {"skin": "dark", "hair": "blond", "outfit": "green"},
                "name": str(self.folder / "human"),
                "preview": True,
            },
        ).structured_content
        path = Path(rendered["canvas"])
        manifest, master = read_project(path)
        self.assertEqual(manifest.recipe, rendered["recipe"])
        assert manifest.recipe is not None
        self.assertEqual(manifest.recipe["registry_revision"], rev)
        self.assertEqual(master.size, (24, 32))
        copied = call(
            "render_sprite", {"recipe_path": str(path), "path": str(self.folder / "copy.png")}
        ).structured_content
        with Image.open(copied["canvas"]) as exported:
            self.assertEqual(master.tobytes(), exported.convert("RGBA").tobytes())
        changed = call(
            "render_sprite",
            {
                "recipe_path": str(path),
                "parameters": {"outfit": "red"},
                "path": str(self.folder / "changed.png"),
            },
        ).structured_content
        with Image.open(changed["canvas"]) as img:
            self.assertNotEqual(master.tobytes(), img.convert("RGBA").tobytes())
        error = call(
            "render_sprite",
            {
                "recipe_id": "human/female",
                "parameters": {"hair": "unknown"},
                "path": str(self.folder / "invalid.png"),
            },
            raise_on_error=False,
        )
        self.assertTrue(error.is_error)
        self.assertFalse((self.folder / "invalid.png").exists())

    def test_schema_rejects_bad_ids_undefined_glyphs_and_unbounded_parameters(self):
        _, recipe = self.registry.get("human/male")
        data = recipe.model_dump()
        data["id"] = "../male"
        with self.assertRaises(ValueError):
            RegistryRecipe.model_validate(data)
        data = recipe.model_dump()
        data["render"]["rows"][0] = "X" * data["canvas"]["width"]
        with self.assertRaises(ValueError):
            RegistryRecipe.model_validate(data)
        data = recipe.model_dump()
        data["parameters"]["extra"] = {
            "default": "a",
            "options": ["a", "b", "c", "d", "e", "f", "g", "h"],
        }
        with self.assertRaises(ValueError):
            RegistryRecipe.model_validate(data)

    def test_remote_revision_cache_and_offline_fallback(self):
        registry = RecipeRegistry(cache_dir=self.folder / "cache")
        fetched = []

        def download(url, limit):
            fetched.append(url)
            if "/git/ref/heads/main" in url:
                return json.dumps({"object": {"sha": REVISION}}).encode()
            self.assertIn(f"/{REVISION}/recipes/", url)
            filename = url.split(f"/{REVISION}/recipes/")[1]
            return (ROOT / filename).read_bytes()

        with patch("pixelcraft_mcp.core.recipe_registry._download", side_effect=download):
            rev, _ = registry.snapshot()
            self.assertEqual(rev, REVISION)
            _, first = registry.get("human/male", rev)
            self.assertEqual(len(fetched), 3)
        with patch(
            "pixelcraft_mcp.core.recipe_registry._download", side_effect=URLError("offline")
        ):
            rev, _ = registry.snapshot(refresh=True)
            _, cached = registry.get("human/male", rev)
        self.assertEqual(cached, first)
        with patch("pixelcraft_mcp.core.recipe_registry._download", return_value=b"{}"):
            with self.assertRaisesRegex(ValueError, "checksum"):
                registry.get("sword/katana", REVISION)
        self.assertFalse((self.folder / "cache" / REVISION / "sword/katana.json").exists())
        with self.assertRaisesRegex(ValueError, "Recipe IDs"):
            registry.get("../male")


if __name__ == "__main__":
    unittest.main()
