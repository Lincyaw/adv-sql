from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import slow_query_demo_loop
from scripts.slow_query_demo_campaign_views import materialize_research_view


class SlowQueryDemoCampaignViewsTests(unittest.TestCase):
    def test_materialize_research_view_contains_campaign_input_and_baseline(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            baseline_dir = fake_root / "baselines" / "pg_demo_01"
            baseline_dir.mkdir(parents=True)
            (baseline_dir / "manifest.json").write_text(
                json.dumps({"baseline_id": "pg_demo_01", "engine": "postgresql"}, indent=2) + "\n"
            )
            knowledge_researcher = fake_root / "knowledge" / "researcher"
            knowledge_researcher.mkdir(parents=True)
            (knowledge_researcher / "prompt.md").write_text("research prompt\n")
            knowledge_generator = fake_root / "knowledge" / "generator"
            knowledge_generator.mkdir(parents=True)
            (knowledge_generator / "prompt.md").write_text("generator prompt\n")

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root), patch(
                "scripts.slow_query_demo_campaign_views.ROOT", fake_root
            ):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                slow_query_demo_loop.refresh_research_input(campaign_paths)
                output_dir = fake_root / "views"
                materialize_research_view(str(campaign_paths.campaign_dir), output_dir)

            self.assertTrue((output_dir / "campaign/manifest.json").exists())
            self.assertTrue((output_dir / "campaign/program.md").exists())
            self.assertTrue((output_dir / "campaign/workspace/research_input.json").exists())
            self.assertTrue((output_dir / "knowledge/researcher/prompt.md").exists())
            self.assertTrue((output_dir / "knowledge/generator/prompt.md").exists())
            self.assertTrue((output_dir / "baselines/pg_demo_01/manifest.json").exists())


if __name__ == "__main__":
    unittest.main()
