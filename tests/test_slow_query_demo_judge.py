from __future__ import annotations
from pathlib import Path
import tempfile
import unittest

from scripts.slow_query_demo_common import CasePaths, ensure_case_directories, write_json
from scripts.slow_query_demo_judge import judge_case


class SlowQueryDemoJudgeTests(unittest.TestCase):
    def test_judge_accepts_more_specific_non_sargable_subtype(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = CasePaths(Path(tmp_dir) / "case_0001")
            ensure_case_directories(paths)
            write_json(paths.truth_json, {"root_causes": ["non_sargable_predicate"]})
            write_json(
                paths.diagnosis_json,
                {
                    "root_causes": ["implicit_timestamp_cast_on_shipdate"],
                    "summary": "An implicit cast on shipdate blocks the index path.",
                },
            )
            write_json(paths.verdict_json, {"repair_pass": True})

            result = judge_case(paths)

            self.assertEqual("family_match", result.relevance)
            self.assertTrue(result.diagnosis_pass)
            self.assertTrue(paths.judgement_json.exists())

    def test_judge_marks_unrelated_answer_as_failure(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = CasePaths(Path(tmp_dir) / "case_0001")
            ensure_case_directories(paths)
            write_json(paths.truth_json, {"root_causes": ["stale_statistics"]})
            write_json(
                paths.diagnosis_json,
                {
                    "root_causes": ["missing_suitable_composite_index"],
                    "summary": "The composite index is missing.",
                },
            )
            write_json(paths.verdict_json, {"repair_pass": False})

            result = judge_case(paths)

            self.assertFalse(result.diagnosis_pass)
            self.assertIn(result.relevance, {"partial", "unrelated"})


if __name__ == "__main__":
    unittest.main()
