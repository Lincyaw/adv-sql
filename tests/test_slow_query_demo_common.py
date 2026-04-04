from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest

from scripts.slow_query_demo_common import (
    CampaignPaths,
    CasePaths,
    append_event,
    ensure_campaign_directories,
    ensure_case_directories,
    load_env_file,
    next_case_id,
    read_json,
    sha256_text,
    write_json,
)


class SlowQueryDemoCommonTests(unittest.TestCase):
    def test_case_directories_are_created(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = CasePaths(case_dir=Path(tmp_dir) / "case_0001")
            ensure_case_directories(paths)

            self.assertTrue(paths.generator_dir.exists())
            self.assertTrue(paths.generator_references_dir.exists())
            self.assertTrue(paths.public_dir.exists())
            self.assertTrue(paths.hidden_dir.exists())
            self.assertTrue(paths.diagnoser_dir.exists())
            self.assertTrue(paths.verifier_dir.exists())
            self.assertTrue(paths.judge_dir.exists())

    def test_campaign_directories_are_created(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = CampaignPaths(campaign_dir=Path(tmp_dir) / "campaign_0001")
            ensure_campaign_directories(paths)

            self.assertTrue(paths.workspace_dir.exists())
            self.assertTrue(paths.current_candidate_dir.exists())
            self.assertTrue(paths.current_candidate.references_dir.exists())
            self.assertTrue(paths.current_candidate.scenario_dir.exists())
            self.assertTrue(paths.role_views_dir.exists())
            self.assertTrue(paths.memory_dir.exists())

    def test_write_and_read_json_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            json_path = Path(tmp_dir) / "artifact.json"
            payload = {"root_causes": ["missing_suitable_composite_index"]}

            write_json(json_path, payload)
            loaded = read_json(json_path)

            self.assertEqual(payload, loaded)

    def test_append_event_assigns_monotonic_steps(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = CasePaths(case_dir=Path(tmp_dir) / "case_0001")
            ensure_case_directories(paths)

            append_event(
                paths,
                actor="generator",
                action="write",
                summary="created mutate.sql",
                target="generator/scenario/mutate.sql",
            )
            append_event(
                paths,
                actor="runner",
                action="run",
                summary="captured evidence",
            )

            lines = paths.events_jsonl.read_text().splitlines()
            first = json.loads(lines[0])
            second = json.loads(lines[1])

            self.assertEqual(1, first["step"])
            self.assertEqual(2, second["step"])

    def test_load_env_file_ignores_blank_lines_and_comments(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            env_path = Path(tmp_dir) / "config.env"
            env_path.write_text(
                "# comment\n\nPGHOST=localhost\nPGOPTIONS=-c work_mem=4MB\n"
            )

            loaded = load_env_file(env_path)

            self.assertEqual(
                {
                    "PGHOST": "localhost",
                    "PGOPTIONS": "-c work_mem=4MB",
                },
                loaded,
            )

    def test_sha256_text_is_stable(self) -> None:
        self.assertEqual(sha256_text("demo"), sha256_text("demo"))

    def test_next_case_id_uses_highest_existing_case_number(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            cases_root = Path(tmp_dir)
            (cases_root / "case_0003").mkdir()
            (cases_root / "case_0042").mkdir()
            (cases_root / "notes").mkdir()

            self.assertEqual("case_0043", next_case_id(cases_root))


if __name__ == "__main__":
    unittest.main()
