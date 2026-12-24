"""Schemas package: every model is defined once and re-exported.

Run: python -m unittest
"""
import importlib
import pkgutil
import unittest

from pydantic import BaseModel

import pixelcraft_mcp.schemas as schemas


class SchemaPackageTest(unittest.TestCase):
    def submodules(self):
        return [m.name for m in pkgutil.iter_modules(schemas.__path__)]

    def test_all_exports_resolve_and_are_unique(self):
        self.assertEqual(len(schemas.__all__), len(set(schemas.__all__)))
        for name in schemas.__all__:
            self.assertTrue(hasattr(schemas, name), name)

    def test_every_defined_model_is_re_exported(self):
        defined = {}
        for module_name in self.submodules():
            module = importlib.import_module(f"pixelcraft_mcp.schemas.{module_name}")
            for attr, obj in vars(module).items():
                if attr.startswith("_") or getattr(obj, "__module__", "") != module.__name__:
                    continue
                if not (isinstance(obj, type) and issubclass(obj, BaseModel)):
                    continue
                self.assertNotIn(attr, defined, f"{attr} defined in two schema modules")
                defined[attr] = module.__name__
        self.assertTrue(defined)
        for attr in defined:
            self.assertIn(attr, schemas.__all__, attr)

    def test_private_helpers_tools_need_are_exported(self):
        for name in ("_ANCHOR_FRACTIONS", "_TRANSPOSE"):
            self.assertIn(name, schemas.__all__)


if __name__ == "__main__":
    unittest.main()
