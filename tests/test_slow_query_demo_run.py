from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from scripts.slow_query_demo_run import clear_artifact_directory


class SlowQueryDemoRunTests(unittest.TestCase):
    def test_clear_artifact_directory_removes_stale_outputs_but_keeps_dotfiles(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            artifact_dir = Path(tmp_dir) / "public"
            artifact_dir.mkdir()
            (artifact_dir / ".gitkeep").write_text("")
            (artifact_dir / "evidence.json").write_text("{}")
            nested_dir = artifact_dir / "nested"
            nested_dir.mkdir()
            (nested_dir / "stale.txt").write_text("stale")

            clear_artifact_directory(artifact_dir)

            self.assertTrue((artifact_dir / ".gitkeep").exists())
            self.assertFalse((artifact_dir / "evidence.json").exists())
            self.assertFalse(nested_dir.exists())


if __name__ == "__main__":
    unittest.main()
