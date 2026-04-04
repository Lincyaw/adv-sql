from __future__ import annotations

from pathlib import Path
import tempfile
import unittest

from scripts.slow_query_demo_role_views import materialize_role_views


class SlowQueryDemoRoleViewsTests(unittest.TestCase):
    def test_generator_view_isolated_from_diagnoser_and_verifier_only_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "views"
            materialize_role_views("cases/case_0001", output_dir)

            generator_root = output_dir / "generator"
            self.assertTrue((generator_root / "knowledge/generator/prompt.md").exists())
            self.assertTrue(
                (generator_root / "knowledge/generator/benchmark_baselines.md").exists()
            )
            self.assertTrue(
                (generator_root / "cases/case_0001/generator/proposal.json").exists()
            )
            self.assertTrue(
                (generator_root / "cases/case_0001/generator/scenario/case.json").exists()
            )
            self.assertTrue(
                (generator_root / "baselines/pg_demo_01/manifest.json").exists()
            )
            self.assertTrue(
                (
                    generator_root
                    / "baselines/pg_demo_01/queries/q_orders_by_customer.sql"
                ).exists()
            )
            self.assertFalse(
                (generator_root / "knowledge/diagnoser/prompt.md").exists()
            )
            self.assertFalse((generator_root / "cases/case_0001/public/evidence.json").exists())
            self.assertFalse((generator_root / "cases/case_0001/hidden/truth.json").exists())

    def test_diagnoser_view_exposes_only_public_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "views"
            materialize_role_views("cases/case_0001", output_dir)

            diagnoser_root = output_dir / "diagnoser"
            self.assertTrue((diagnoser_root / "knowledge/diagnoser/prompt.md").exists())
            self.assertTrue((diagnoser_root / "cases/case_0001/public/evidence.json").exists())
            self.assertTrue((diagnoser_root / "cases/case_0001/public/metrics.json").exists())
            self.assertFalse((diagnoser_root / "cases/case_0001/generator/proposal.json").exists())
            self.assertFalse((diagnoser_root / "cases/case_0001/hidden/truth.json").exists())

    def test_verifier_view_includes_hidden_truth_and_diagnosis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "views"
            materialize_role_views("cases/case_0001", output_dir)

            verifier_root = output_dir / "verifier"
            self.assertTrue((verifier_root / "knowledge/verifier/prompt.md").exists())
            self.assertTrue((verifier_root / "cases/case_0001/public/evidence.json").exists())
            self.assertTrue((verifier_root / "cases/case_0001/hidden/truth.json").exists())
            self.assertTrue(
                (verifier_root / "cases/case_0001/diagnoser/diagnosis.json").exists()
            )
            self.assertFalse((verifier_root / "cases/case_0001/generator/proposal.json").exists())

    def test_judge_view_includes_hidden_truth_and_diagnosis_without_generator_inputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            output_dir = Path(tmp_dir) / "views"
            materialize_role_views("cases/case_0001", output_dir)

            judge_root = output_dir / "judge"
            self.assertTrue((judge_root / "knowledge/judge/prompt.md").exists())
            self.assertTrue((judge_root / "cases/case_0001/public/evidence.json").exists())
            self.assertTrue((judge_root / "cases/case_0001/hidden/truth.json").exists())
            self.assertTrue((judge_root / "cases/case_0001/diagnoser/diagnosis.json").exists())
            self.assertFalse((judge_root / "cases/case_0001/generator/proposal.json").exists())


if __name__ == "__main__":
    unittest.main()
