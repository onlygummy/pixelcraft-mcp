"""Read the public recipe catalog at an immutable GitHub revision.

The repository owns recipe data; the installed package only contains the
validator and interpreter. Never execute instructions/code from recipe files.
"""

from __future__ import annotations

import json
import os
import re
import time
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from urllib.error import URLError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from PIL import Image

from pixelcraft_mcp.schemas.registry import RecipeIndex, RecipeMetadata, RegistryRecipe

_REPO = "onlygummy/pixelcraft-mcp"
_REF_URL = f"https://api.github.com/repos/{_REPO}/git/ref/heads/main"
_RAW = f"https://raw.githubusercontent.com/{_REPO}"
_MAX_INDEX = 2 * 1024 * 1024
_MAX_RECIPE = 256 * 1024
_TTL = 3600
_REMOTE_REVISION = re.compile(r"[0-9a-f]{40}\Z")
_RECIPE_ID = re.compile(r"[a-z][a-z0-9_-]{0,62}/[a-z][a-z0-9_-]{0,62}\Z")


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def _download(url: str, limit: int) -> bytes:
    request = Request(
        url, headers={"User-Agent": "pixelcraft-mcp-recipe-registry", "Accept": "application/json"}
    )
    with build_opener(_NoRedirect()).open(request, timeout=8) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Recipe registry response exceeds its size limit.")
    return data


def _read(path: Path, limit: int) -> bytes:
    with path.open("rb") as file:
        data = file.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Recipe file exceeds its size limit.")
    return data


def _atomic_write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as file:
            tmp = Path(file.name)
            file.write(data)
        tmp.replace(path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def _cache_dir() -> Path:
    configured = os.environ.get("PIXELCRAFT_RECIPE_CACHE")
    if configured:
        return Path(configured).expanduser()
    root = os.environ.get("XDG_CACHE_HOME") or os.environ.get("LOCALAPPDATA")
    return (Path(root) if root else Path.home() / ".cache") / "pixelcraft-mcp" / "recipes"


def recipe_metadata(recipe: RegistryRecipe) -> RecipeMetadata:
    return RecipeMetadata.model_validate(
        recipe.model_dump(include=set(RecipeMetadata.model_fields))
    )


class RecipeRegistry:
    def __init__(self, *, local_dir: Path | None = None, cache_dir: Path | None = None):
        self.local_dir = local_dir
        self.cache_dir = cache_dir if cache_dir is not None else _cache_dir()

    @classmethod
    def from_environment(cls) -> RecipeRegistry:
        local = os.environ.get("PIXELCRAFT_RECIPE_DIR")
        return cls(local_dir=Path(local).expanduser() if local else None)

    def _index_at(self, revision: str) -> RecipeIndex:
        if not _REMOTE_REVISION.fullmatch(revision):
            raise ValueError("A GitHub recipe revision must be a full commit SHA.")
        path = self.cache_dir / revision / "index.json"
        try:
            return RecipeIndex.model_validate_json(_read(path, _MAX_INDEX))
        except (OSError, ValueError):
            data = _download(f"{_RAW}/{revision}/recipes/index.json", _MAX_INDEX)
            index = RecipeIndex.model_validate_json(data)
            _atomic_write(path, data)
            return index

    def _cached_ref(self) -> tuple[str, float] | None:
        try:
            data = json.loads(_read(self.cache_dir / "latest.json", 4096))
            revision, timestamp = data["revision"], float(data["timestamp"])
            if isinstance(revision, str) and _REMOTE_REVISION.fullmatch(revision):
                return revision, timestamp
        except (OSError, ValueError, TypeError, KeyError):
            pass
        return None

    def snapshot(
        self, revision: str | None = None, *, refresh: bool = False
    ) -> tuple[str, RecipeIndex]:
        if self.local_dir is not None:
            data = _read(self.local_dir / "index.json", _MAX_INDEX)
            current = "local-" + sha256(data).hexdigest()
            if revision is not None and revision != current:
                raise ValueError(
                    "Local recipe registry changed; search again for its new revision."
                )
            return current, RecipeIndex.model_validate_json(data)
        if revision is not None:
            return revision, self._index_at(revision)
        cached = self._cached_ref()
        if cached is not None and not refresh and 0 <= time.time() - cached[1] < _TTL:
            try:
                return cached[0], self._index_at(cached[0])
            except (OSError, URLError, ValueError):
                pass
        try:
            ref = json.loads(_download(_REF_URL, 16384))["object"]["sha"]
            index = self._index_at(ref)
        except (OSError, URLError, ValueError, TypeError, KeyError) as exc:
            if cached is not None:
                try:
                    return cached[0], self._index_at(cached[0])
                except (OSError, URLError, ValueError):
                    pass
            raise ValueError(
                "Recipe Registry unavailable: connect to GitHub or populate the local cache."
            ) from exc
        _atomic_write(
            self.cache_dir / "latest.json",
            json.dumps({"revision": ref, "timestamp": time.time()}).encode(),
        )
        return ref, index

    def get(self, recipe_id: str, revision: str | None = None) -> tuple[str, RegistryRecipe]:
        if not _RECIPE_ID.fullmatch(recipe_id):
            raise ValueError("Recipe IDs use category/name, not paths or URLs.")
        actual, index = self.snapshot(revision)
        entry = next((item for item in index.recipes if item.id == recipe_id), None)
        if entry is None:
            raise ValueError(f"Unknown recipe {recipe_id!r}. Search its category first.")
        relative = f"{recipe_id}.json"
        cache_path = None
        if self.local_dir is not None:
            data = _read(self.local_dir / relative, _MAX_RECIPE)
        else:
            path = self.cache_dir / actual / relative
            try:
                cached = _read(path, _MAX_RECIPE)
            except (OSError, ValueError):
                cached = b""
            if sha256(cached).hexdigest() == entry.sha256:
                data = cached
            else:
                data = _download(f"{_RAW}/{actual}/recipes/{relative}", _MAX_RECIPE)
                cache_path = path
        if sha256(data).hexdigest() != entry.sha256:
            raise ValueError("Recipe checksum does not match the pinned registry index.")
        recipe = RegistryRecipe.model_validate_json(data)
        if recipe_metadata(recipe) != RecipeMetadata.model_validate(
            entry.model_dump(exclude={"sha256"})
        ):
            raise ValueError("Recipe metadata does not match the registry index.")
        if cache_path is not None:
            _atomic_write(cache_path, data)
        return actual, recipe


def render_registry_recipe(
    recipe: RegistryRecipe, parameters: dict[str, str]
) -> tuple[Image.Image, dict[str, str]]:
    values = recipe.select(parameters)
    rows, palette = recipe.resolve(values)
    colors = {
        key: tuple(bytes.fromhex(value[1:]) + (b"\xff" if len(value) == 7 else b""))
        for key, value in palette.items()
    }
    image = Image.new("RGBA", (recipe.canvas.width, recipe.canvas.height))
    image.putdata(
        [colors[glyph] if glyph != "." else (0, 0, 0, 0) for row in rows for glyph in row]
    )
    return image, values
