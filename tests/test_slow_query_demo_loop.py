from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import slow_query_demo_loop
from scripts.slow_query_demo_common import CampaignPaths, CasePaths, write_json


class SlowQueryDemoLoopTests(unittest.TestCase):
    def test_initialize_campaign_creates_program_workspace_and_memory_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )

            self.assertTrue(paths.manifest_json.exists())
            self.assertTrue(paths.program_md.exists())
            self.assertTrue(paths.current_candidate_dir.exists())
            self.assertTrue(paths.research_input_json.parent.exists())
            self.assertTrue(paths.research_log_jsonl.exists())
            self.assertTrue(paths.accepted_cases_jsonl.exists())
            self.assertTrue(paths.rejected_cases_jsonl.exists())
            self.assertTrue(paths.judged_cases_jsonl.exists())

    def test_refresh_research_input_includes_program_and_baseline_manifest(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            baseline_dir = fake_root / "baselines" / "pg_demo_01"
            baseline_dir.mkdir(parents=True)
            (baseline_dir / "manifest.json").write_text(
                json.dumps({"baseline_id": "pg_demo_01", "engine": "postgresql"}, indent=2) + "\n"
            )

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                payload = slow_query_demo_loop.refresh_research_input(campaign_paths)

            self.assertEqual("pg_demo_01", payload["campaign"]["baseline_id"])
            self.assertEqual("pg_demo_01", payload["baseline_manifest"]["baseline_id"])
            self.assertTrue(campaign_paths.research_input_json.exists())

    def test_promote_candidate_mutations_writes_workspace_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                candidate_payload = {
                    "proposal": {"atom": "non_sargable_predicate"},
                    "scenario": {
                        "case": {"target_query_id": "q_orders_by_customer"},
                        "workload_sql": "select 1;",
                        "mutate_sql": "analyze orders;",
                    },
                    "notes": "keep this candidate pure",
                }
                campaign_paths.current_candidate.candidate_mutations_json.write_text(
                    json.dumps(candidate_payload, indent=2) + "\n"
                )

                result = slow_query_demo_loop.promote_candidate_mutations(campaign_paths)

            self.assertIn("proposal_path", result)
            self.assertTrue(campaign_paths.current_candidate.proposal_json.exists())
            self.assertTrue((campaign_paths.current_candidate.scenario_dir / "case.json").exists())
            self.assertTrue((campaign_paths.current_candidate.scenario_dir / "workload.sql").exists())
            self.assertTrue((campaign_paths.current_candidate.scenario_dir / "mutate.sql").exists())
            self.assertTrue(campaign_paths.current_candidate.notes_md.exists())

    def test_promote_candidate_mutations_clears_stale_optional_scenario_files(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                first_payload = {
                    "proposal": {"atom": "stale_statistics"},
                    "scenario": {
                        "case": {"target_query_id": "q_orders_by_customer"},
                        "workload_sql": "select 1;",
                        "mutate_sql": "analyze orders;",
                    },
                }
                campaign_paths.current_candidate.candidate_mutations_json.write_text(
                    json.dumps(first_payload, indent=2) + "\n"
                )
                slow_query_demo_loop.promote_candidate_mutations(campaign_paths)
                self.assertTrue((campaign_paths.current_candidate.scenario_dir / "mutate.sql").exists())

                second_payload = {
                    "proposal": {"atom": "non_sargable_predicate"},
                    "scenario": {
                        "case": {"target_query_id": "q_orders_by_customer"},
                        "workload_sql": "select 1;",
                    },
                }
                campaign_paths.current_candidate.candidate_mutations_json.write_text(
                    json.dumps(second_payload, indent=2) + "\n"
                )
                slow_query_demo_loop.promote_candidate_mutations(campaign_paths)

            self.assertFalse((campaign_paths.current_candidate.scenario_dir / "mutate.sql").exists())

    def test_promote_candidate_mutations_clears_stale_diagnoser_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                write_json(
                    campaign_paths.current_candidate.diagnosis_json,
                    {"root_causes": ["stale_statistics"]},
                )
                campaign_paths.current_candidate.fix_sql.write_text("analyze public.orders;\n")
                candidate_payload = {
                    "proposal": {"atom": "non_sargable_predicate"},
                    "scenario": {
                        "case": {"target_query_id": "q_orders_by_customer"},
                        "workload_sql": "select 1;",
                    },
                }
                campaign_paths.current_candidate.candidate_mutations_json.write_text(
                    json.dumps(candidate_payload, indent=2) + "\n"
                )

                slow_query_demo_loop.promote_candidate_mutations(campaign_paths)

            self.assertFalse(campaign_paths.current_candidate.diagnosis_json.exists())
            self.assertFalse(campaign_paths.current_candidate.fix_sql.exists())

    def test_stage_current_candidate_copies_workspace_into_new_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            campaign_paths = CampaignPaths(fake_root / "campaigns" / "campaign_alpha")

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                campaign_paths.current_candidate.proposal_json.write_text(
                    json.dumps({"atom": "non_sargable_predicate"}, indent=2) + "\n"
                )
                campaign_paths.current_candidate.scenario_dir.joinpath("case.json").write_text(
                    json.dumps({"target_query_id": "q_orders_by_customer"}, indent=2) + "\n"
                )
                campaign_paths.current_candidate.scenario_dir.joinpath("workload.sql").write_text(
                    "select 1;\n"
                )
                campaign_paths.current_candidate.references_dir.joinpath("note.md").write_text(
                    "reference\n"
                )

                case_paths = slow_query_demo_loop.stage_current_candidate(
                    campaign_paths,
                    case_id="case_9999",
                )

            self.assertTrue(case_paths.manifest_json.exists())
            self.assertTrue(case_paths.proposal_json.exists())
            self.assertTrue(case_paths.case_json.exists())
            self.assertTrue(case_paths.workload_sql.exists())
            staged_case = json.loads(case_paths.case_json.read_text())
            self.assertEqual("case_9999", staged_case["case_id"])
            self.assertEqual("pg_demo_01", staged_case["baseline_id"])

    def test_stage_current_candidate_overwrites_stale_case_identity_from_template(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            campaign_paths = CampaignPaths(fake_root / "campaigns" / "campaign_alpha")

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                campaign_paths.current_candidate.proposal_json.write_text(
                    json.dumps({"atom": "stale_statistics"}, indent=2) + "\n"
                )
                campaign_paths.current_candidate.scenario_dir.joinpath("case.json").write_text(
                    json.dumps(
                        {
                            "case_id": "case_seed_0042",
                            "baseline_id": "wrong_baseline",
                            "engine": "sqlite",
                            "target_query_id": "q_orders_by_customer",
                        },
                        indent=2,
                    )
                    + "\n"
                )
                campaign_paths.current_candidate.scenario_dir.joinpath("workload.sql").write_text(
                    "select 1;\n"
                )

                case_paths = slow_query_demo_loop.stage_current_candidate(
                    campaign_paths,
                    case_id="case_9996",
                )

            staged_case = json.loads(case_paths.case_json.read_text())
            self.assertEqual("case_9996", staged_case["case_id"])
            self.assertEqual("pg_demo_01", staged_case["baseline_id"])
            self.assertEqual("postgresql", staged_case["engine"])

    def test_stage_current_candidate_preserves_research_notes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            campaign_paths = CampaignPaths(fake_root / "campaigns" / "campaign_alpha")

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                campaign_paths.current_candidate.proposal_json.write_text(
                    json.dumps({"atom": "stale_statistics"}, indent=2) + "\n"
                )
                campaign_paths.current_candidate.research_notes_md.write_text("why this should work\n")
                campaign_paths.current_candidate.scenario_dir.joinpath("case.json").write_text(
                    json.dumps({"target_query_id": "q_orders_by_customer"}, indent=2) + "\n"
                )
                campaign_paths.current_candidate.scenario_dir.joinpath("workload.sql").write_text(
                    "select 1;\n"
                )
                case_paths = slow_query_demo_loop.stage_current_candidate(
                    campaign_paths,
                    case_id="case_9998",
                )

            self.assertTrue((case_paths.generator_dir / "research_notes.md").exists())

    def test_stage_current_candidate_copies_optional_diagnoser_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            campaign_paths = CampaignPaths(fake_root / "campaigns" / "campaign_alpha")

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                campaign_paths.current_candidate.proposal_json.write_text(
                    json.dumps({"atom": "non_sargable_predicate"}, indent=2) + "\n"
                )
                write_json(
                    campaign_paths.current_candidate.diagnosis_json,
                    {"root_causes": ["non_sargable_predicate"], "summary": "cast blocks index"},
                )
                campaign_paths.current_candidate.fix_query_sql.write_text("select 1;\n")
                campaign_paths.current_candidate.scenario_dir.joinpath("case.json").write_text(
                    json.dumps({"target_query_id": "q_orders_by_customer"}, indent=2) + "\n"
                )
                campaign_paths.current_candidate.scenario_dir.joinpath("workload.sql").write_text(
                    "select 1;\n"
                )
                case_paths = slow_query_demo_loop.stage_current_candidate(
                    campaign_paths,
                    case_id="case_9997",
                )

            self.assertTrue(case_paths.diagnosis_json.exists())
            self.assertTrue(case_paths.fix_query_sql.exists())

    def test_record_decision_writes_to_campaign_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                record = slow_query_demo_loop.record_decision(
                    campaign_paths,
                    case_id="case_1234",
                    decision="accept",
                    reason="passed purity and repair checks",
                )

            self.assertEqual("accept", record["decision"])
            accepted_lines = campaign_paths.accepted_cases_jsonl.read_text().splitlines()
            self.assertEqual(1, len(accepted_lines))
            self.assertIn("case_1234", accepted_lines[0])

    def test_record_judgement_writes_to_campaign_memory(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                record = slow_query_demo_loop.record_judgement(
                    campaign_paths,
                    case_id="case_1234",
                    judgement={
                        "relevance": "mechanism_related",
                        "diagnosis_pass": True,
                        "repair_pass": True,
                    },
                )

            self.assertEqual("mechanism_related", record["relevance"])
            judged_lines = campaign_paths.judged_cases_jsonl.read_text().splitlines()
            self.assertEqual(1, len(judged_lines))
            self.assertIn("case_1234", judged_lines[0])

    def test_cycle_once_runs_judge_when_staged_case_has_diagnosis(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            campaign_paths = CampaignPaths(fake_root / "campaigns" / "campaign_alpha")
            case_dir = fake_root / "cases" / "case_1234"
            case_paths = CasePaths(case_dir)
            case_dir.mkdir(parents=True)
            case_paths.diagnoser_dir.mkdir(parents=True)
            write_json(case_paths.diagnosis_json, {"root_causes": ["stale_statistics"]})

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root):
                slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="pg_demo_01",
                )
                with patch.object(
                    slow_query_demo_loop,
                    "run_case_once",
                    return_value={"case_id": "case_1234", "case_dir": str(case_dir)},
                ), patch.object(
                    slow_query_demo_loop,
                    "judge_case_once",
                    return_value={
                        "case_id": "case_1234",
                        "verifier": {"repair_pass": True},
                        "judge": {
                            "relevance": "family_match",
                            "diagnosis_pass": True,
                            "repair_pass": True,
                        },
                    },
                ):
                    payload = slow_query_demo_loop.cycle_once(campaign_paths)

            self.assertEqual("judged", payload["status"])


if __name__ == "__main__":
    unittest.main()
