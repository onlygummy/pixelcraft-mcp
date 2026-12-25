"""Craft guides loaded from the packaged pixel-art Agent Skill markdown files."""

from __future__ import annotations

from importlib import resources
from importlib.resources.abc import Traversable

# The skill lives inside the package so wheels ship it with the server.
SKILL_DIR_NAME = "pixel-art"
_REFERENCE_TOPICS = (
    "sizing",
    "color",
    "shading",
    "dithering",
    "materials",
    "characters",
    "scenes",
    "animation",
)


def _skill_root() -> Traversable:
    """Return the packaged skill folder as a traversable resource."""
    return resources.files("pixelcraft_mcp.data").joinpath("skills", SKILL_DIR_NAME)


def _read_markdown(path: Traversable) -> str:
    """Read one markdown resource as LF-normalized UTF-8 text."""
    return path.read_text(encoding="utf-8").replace("\r\n", "\n")


def _split_frontmatter(text: str, name: str) -> tuple[dict[str, str], str]:
    """Split YAML frontmatter from a markdown body and validate its keys."""
    if not text.startswith("---\n"):
        raise ValueError(f"{name} must start with YAML frontmatter ('---').")
    end = text.find("\n---\n", 4)
    if end == -1:
        raise ValueError(f"{name} frontmatter must end with a closing '---' line.")
    header = text[4:end]
    body = text[end + len("\n---\n") :]
    meta: dict[str, str] = {}
    for line in header.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        key, sep, value = stripped.partition(":")
        if not sep:
            raise ValueError(f"{name} frontmatter line is not 'key: value': {line!r}")
        meta[key.strip()] = value.strip()
    for key in ("name", "description"):
        if not meta.get(key):
            raise ValueError(f"{name} frontmatter must define {key!r}.")
    if meta["name"] != SKILL_DIR_NAME:
        raise ValueError(f"{name} frontmatter name {meta['name']!r} must match {SKILL_DIR_NAME!r}.")
    return meta, body


def _load_files() -> dict[str, str]:
    """Load the authored skill files keyed by relative path."""
    root = _skill_root()
    files = {"SKILL.md": _read_markdown(root.joinpath("SKILL.md"))}
    refs = root.joinpath("references")
    for topic in _REFERENCE_TOPICS:
        files[f"references/{topic}.md"] = _read_markdown(refs.joinpath(f"{topic}.md"))
    return files


_RAW_FILES = _load_files()
_FRONTMATTER, _WORKFLOW = _split_frontmatter(_RAW_FILES["SKILL.md"], "SKILL.md")

SKILL_NAME = _FRONTMATTER["name"]
SKILL_DESCRIPTION = _FRONTMATTER["description"]

# Keep the historical API: the workflow is the SKILL.md body, and each reference
# file is a guide topic with the same name.
GUIDES: dict[str, str] = {"workflow": _WORKFLOW.strip()}
for _topic in _REFERENCE_TOPICS:
    GUIDES[_topic] = _RAW_FILES[f"references/{_topic}.md"].strip()
GUIDE_TOPICS = list(GUIDES.keys())


def skill_files() -> dict[str, str]:
    """Return a copy of the skill files ready for FastMCP's Skill.from_files."""
    return dict(_RAW_FILES)
