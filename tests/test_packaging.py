"""Packaging tests: the built wheel must ship the packaged skill markdown."""

from __future__ import annotations

import shutil
import subprocess
import tempfile
import unittest
import zipfile
from pathlib import Path

from pixelcraft_mcp.data.guides import GUIDE_TOPICS

REPO_ROOT = Path(__file__).resolve().parents[1]
SKILL_PREFIX = "pixelcraft_mcp/data/skills/pixel-art/"


class WheelSkillFilesTest(unittest.TestCase):
    def test_wheel_ships_skill_markdown(self):
        uv = shutil.which("uv")
        assert uv is not None, "uv is required to build the wheel for this test."
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp)
            result = subprocess.run(
                [uv, "build", "--wheel", "--out-dir", str(out_dir), "--no-create-gitignore"],
                cwd=REPO_ROOT,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            wheels = list(out_dir.glob("pixelcraft_mcp-*.whl"))
            self.assertEqual(len(wheels), 1, f"expected one wheel, got {wheels}")
            with zipfile.ZipFile(wheels[0]) as zf:
                names = set(zf.namelist())
                expected = ["SKILL.md"]
                expected += [
                    f"references/{topic}.md" for topic in GUIDE_TOPICS if topic != "workflow"
                ]
                for relative in expected:
                    member = f"{SKILL_PREFIX}{relative}"
                    self.assertIn(member, names)
                    source = (
                        REPO_ROOT
                        / "src"
                        / "pixelcraft_mcp"
                        / "data"
                        / "skills"
                        / "pixel-art"
                        / relative
                    )
                    shipped = zf.read(member).decode("utf-8").replace("\r\n", "\n")
                    self.assertEqual(
                        shipped, source.read_text(encoding="utf-8").replace("\r\n", "\n")
                    )


if __name__ == "__main__":
    unittest.main()
