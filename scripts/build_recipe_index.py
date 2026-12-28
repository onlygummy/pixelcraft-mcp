"""Generate or verify the category-first recipe index from the root recipe files."""

from __future__ import annotations

import argparse
import json
from hashlib import sha256
from pathlib import Path

from pixelcraft_mcp.core.recipe_registry import recipe_metadata
from pixelcraft_mcp.schemas.registry import RecipeIndex, RecipeIndexEntry, RegistryRecipe


def build(root: Path) -> bytes:
    entries = []
    files = sorted(path for path in root.rglob("*.json") if path != root / "index.json")
    for path in files:
        data = path.read_bytes()
        recipe = RegistryRecipe.model_validate_json(data)
        if path.relative_to(root).as_posix() != f"{recipe.id}.json":
            raise ValueError(f"File path {path} does not match recipe ID {recipe.id}.")
        entries.append(
            RecipeIndexEntry(
                **recipe_metadata(recipe).model_dump(), sha256=sha256(data).hexdigest()
            )
        )
    if not entries:
        raise ValueError("Recipe Registry is empty.")
    index = RecipeIndex(version=1, recipes=entries)
    return (json.dumps(index.model_dump(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--check", action="store_true", help="Fail if the checked-in index is stale"
    )
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1] / "recipes"
    data = build(root)
    index_path = root / "index.json"
    if args.check:
        if not index_path.is_file() or index_path.read_bytes() != data:
            raise SystemExit(
                "Recipe index is stale. Run uv run python scripts/build_recipe_index.py."
            )
    else:
        index_path.write_bytes(data)
    print(f"Validated {len(RecipeIndex.model_validate_json(data).recipes)} recipes.")


if __name__ == "__main__":
    main()
