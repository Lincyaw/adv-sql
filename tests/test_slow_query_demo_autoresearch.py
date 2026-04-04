from __future__ import annotations

import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from scripts import slow_query_demo_autoresearch, slow_query_demo_loop
from scripts.slow_query_demo_common import CampaignPaths, CasePaths, ensure_case_directories, write_json


class SlowQueryDemoAutoResearchTests(unittest.TestCase):
    def test_resolve_agent_provider_prefers_claude_then_codex_then_errors_without_cli(self) -> None:
        with patch("shutil.which", side_effect=["/tmp/claude", "/tmp/codex"]):
            self.assertEqual("claude", slow_query_demo_autoresearch.resolve_agent_provider())
        with patch("shutil.which", side_effect=[None, "/tmp/codex"]):
            self.assertEqual("codex", slow_query_demo_autoresearch.resolve_agent_provider())
        with patch("shutil.which", side_effect=[None, None]):
            with self.assertRaisesRegex(
                slow_query_demo_autoresearch.DemoError,
                "No supported CLI provider found",
            ):
                slow_query_demo_autoresearch.resolve_agent_provider()
        with self.assertRaisesRegex(
            slow_query_demo_autoresearch.DemoError,
            "Unsupported agent provider: local",
        ):
            slow_query_demo_autoresearch.resolve_agent_provider("local")

    def test_generate_candidate_writes_promotable_workspace_payload(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            source_case = CasePaths(fake_root / "cases" / "case_seed_0001")
            ensure_case_directories(source_case)
            write_json(
                source_case.proposal_json,
                {
                    "case_id": "case_seed_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q3_shipping_priority",
                    "intended_root_causes": ["missing_suitable_composite_index"],
                },
            )
            write_json(
                source_case.case_json,
                {
                    "case_id": "case_seed_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "engine": "postgresql",
                    "target_query_id": "q3_shipping_priority",
                    "target_root_causes": ["missing_suitable_composite_index"],
                },
            )
            source_case.workload_sql.write_text("select 1;\n")
            source_case.mutate_sql.write_text("drop index if exists idx_demo;\n")
            source_case.generator_references_dir.joinpath("note.md").write_text("reference body\n")

            catalog = [
                {
                    "template_id": "template_missing_index_q3",
                    "source_case_id": "case_seed_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q3_shipping_priority",
                    "atom": "missing_suitable_composite_index",
                    "estimated_accuracy_prior": 0.95,
                    "estimated_impact_prior": 0.35,
                    "query_family_weight": 1.0,
                }
            ]

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root), patch.object(
                slow_query_demo_autoresearch, "REPO_ROOT", fake_root
            ), patch.object(
                slow_query_demo_autoresearch,
                "run_json_agent",
                return_value={
                    "template_id": "template_missing_index_q3",
                    "notes": "Pick the low-impact template first to calibrate the diagnoser.",
                },
            ):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="tpch_sf0_1_pg",
                )
                result = slow_query_demo_autoresearch.generate_candidate_from_templates(
                    campaign_paths,
                    template_catalog=catalog,
                    provider="claude",
                )

            self.assertEqual("template_missing_index_q3", result["template_id"])
            payload = json.loads(campaign_paths.current_candidate.candidate_mutations_json.read_text())
            self.assertEqual(
                "template_missing_index_q3",
                payload["proposal"]["autoresearch_template_id"],
            )
            self.assertNotIn("case_id", payload["scenario"]["case"])
            self.assertTrue(campaign_paths.current_candidate.research_notes_md.exists())
            self.assertIn(
                "calibrate the diagnoser",
                campaign_paths.current_candidate.research_notes_md.read_text(),
            )

    def test_generate_candidate_raises_when_agent_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            source_case = CasePaths(fake_root / "cases" / "case_seed_0001")
            ensure_case_directories(source_case)
            write_json(
                source_case.proposal_json,
                {
                    "case_id": "case_seed_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q3_shipping_priority",
                    "intended_root_causes": ["missing_suitable_composite_index"],
                },
            )
            write_json(
                source_case.case_json,
                {
                    "case_id": "case_seed_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "engine": "postgresql",
                    "target_query_id": "q3_shipping_priority",
                    "target_root_causes": ["missing_suitable_composite_index"],
                },
            )
            source_case.workload_sql.write_text("select 1;\n")

            catalog = [
                {
                    "template_id": "template_missing_index_q3",
                    "source_case_id": "case_seed_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q3_shipping_priority",
                    "atom": "missing_suitable_composite_index",
                    "estimated_accuracy_prior": 0.95,
                    "estimated_impact_prior": 0.35,
                    "query_family_weight": 1.0,
                }
            ]

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root), patch.object(
                slow_query_demo_autoresearch, "REPO_ROOT", fake_root
            ), patch.object(
                slow_query_demo_autoresearch,
                "resolve_agent_provider",
                return_value="claude",
            ), patch.object(
                slow_query_demo_autoresearch,
                "run_json_agent",
                side_effect=slow_query_demo_autoresearch.DemoError("stale auth"),
            ):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="tpch_sf0_1_pg",
                )
                with self.assertRaisesRegex(slow_query_demo_autoresearch.DemoError, "stale auth"):
                    slow_query_demo_autoresearch.generate_candidate_from_templates(
                        campaign_paths,
                        template_catalog=catalog,
                    )

    def test_diagnose_case_detects_missing_index_from_public_evidence(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            paths = CasePaths(Path(tmp_dir) / "case_0001")
            ensure_case_directories(paths)
            write_json(
                paths.manifest_json,
                {
                    "case_id": "case_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "engine": "postgresql",
                },
            )
            write_json(
                paths.evidence_json,
                {
                    "case_id": "case_0001",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q3_shipping_priority",
                },
            )
            paths.explain_analyze_txt.write_text(
                "=== BASELINE EXPLAIN ANALYZE ===\n"
                "Index Scan using idx_lineitem_orderkey_shipdate on public.lineitem\n\n"
                "=== DEGRADED EXPLAIN ANALYZE ===\n"
                "Parallel Seq Scan on public.lineitem\n"
                "Bitmap Heap Scan on public.customer\n"
            )

            with patch.object(
                slow_query_demo_autoresearch,
                "run_json_agent",
                return_value={
                    "root_causes": ["missing_suitable_composite_index"],
                    "summary": "The supporting access path is missing and the plan broadened into scans.",
                },
            ):
                diagnosis = slow_query_demo_autoresearch.diagnose_case(paths, provider="claude")

            self.assertEqual(["missing_suitable_composite_index"], diagnosis["root_causes"])
            self.assertTrue(paths.fix_sql.exists())
            self.assertIn("create index", paths.fix_sql.read_text().lower())

    def test_diagnose_case_raises_when_agent_fails(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            seed_case = CasePaths(fake_root / "cases" / "case_0007")
            ensure_case_directories(seed_case)
            seed_case.fix_sql.write_text("analyze public.lineitem;\n")

            paths = CasePaths(fake_root / "cases" / "case_0200")
            ensure_case_directories(paths)
            write_json(
                paths.manifest_json,
                {
                    "case_id": "case_0200",
                    "baseline_id": "tpch_sf0_1_pg",
                    "engine": "postgresql",
                },
            )
            write_json(
                paths.evidence_json,
                {
                    "case_id": "case_0200",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q6_discounted_revenue",
                },
            )
            paths.explain_analyze_txt.write_text(
                "=== BASELINE EXPLAIN ANALYZE ===\n"
                "Bitmap Index Scan on idx_lineitem_shipdate_discount_quantity\n\n"
                "=== DEGRADED EXPLAIN ANALYZE ===\n"
                "Bitmap Index Scan on idx_lineitem_shipdate_discount_quantity\n"
            )

            with patch.object(
                slow_query_demo_autoresearch, "REPO_ROOT", fake_root
            ), patch.object(
                slow_query_demo_autoresearch,
                "resolve_agent_provider",
                return_value="claude",
            ), patch.object(
                slow_query_demo_autoresearch,
                "run_json_agent",
                side_effect=slow_query_demo_autoresearch.DemoError("stale auth"),
            ):
                with self.assertRaisesRegex(slow_query_demo_autoresearch.DemoError, "stale auth"):
                    slow_query_demo_autoresearch.diagnose_case(paths)

    def test_diagnose_case_preserves_seed_fix_sql_when_reusing_seed_case(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            paths = CasePaths(fake_root / "cases" / "case_0007")
            ensure_case_directories(paths)
            write_json(
                paths.manifest_json,
                {
                    "case_id": "case_0007",
                    "baseline_id": "tpch_sf0_1_pg",
                    "engine": "postgresql",
                },
            )
            write_json(
                paths.evidence_json,
                {
                    "case_id": "case_0007",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q6_discounted_revenue",
                },
            )
            paths.explain_analyze_txt.write_text(
                "=== BASELINE EXPLAIN ANALYZE ===\n"
                "Bitmap Index Scan on idx_lineitem_shipdate_discount_quantity\n\n"
                "=== DEGRADED EXPLAIN ANALYZE ===\n"
                "Bitmap Index Scan on idx_lineitem_shipdate_discount_quantity\n"
            )
            paths.fix_sql.write_text("analyze public.lineitem;\n")

            with patch.object(slow_query_demo_autoresearch, "REPO_ROOT", fake_root), patch.object(
                slow_query_demo_autoresearch,
                "run_json_agent",
                return_value={
                    "root_causes": ["missing_suitable_composite_index"],
                    "summary": "The plan broadened and lost its selective access path.",
                },
            ):
                diagnosis = slow_query_demo_autoresearch.diagnose_case(paths, provider="claude")

            self.assertEqual(["missing_suitable_composite_index"], diagnosis["root_causes"])
            self.assertEqual("analyze public.lineitem;\n", paths.fix_sql.read_text())

    def test_diagnose_case_raises_when_response_lacks_canonical_root_causes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            paths = CasePaths(fake_root / "cases" / "case_0201")
            ensure_case_directories(paths)
            write_json(
                paths.manifest_json,
                {
                    "case_id": "case_0201",
                    "baseline_id": "tpch_sf0_1_pg",
                    "engine": "postgresql",
                },
            )
            write_json(
                paths.evidence_json,
                {
                    "case_id": "case_0201",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q6_discounted_revenue",
                },
            )
            paths.explain_analyze_txt.write_text(
                "=== BASELINE EXPLAIN ANALYZE ===\n"
                "Index Scan using idx_lineitem_shipdate_discount_quantity on public.lineitem\n\n"
                "=== DEGRADED EXPLAIN ANALYZE ===\n"
                "Parallel Seq Scan on public.lineitem\n"
                "Filter: ((l_shipdate)::timestamp without time zone >= '1994-01-01 00:00:00'::timestamp without time zone)\n"
            )

            with patch.object(slow_query_demo_autoresearch, "REPO_ROOT", fake_root), patch.object(
                slow_query_demo_autoresearch,
                "run_json_agent",
                return_value={
                    "summary": "The degraded plan casts l_shipdate and loses indexability.",
                },
            ):
                with self.assertRaisesRegex(
                    slow_query_demo_autoresearch.DemoError,
                    "canonical root cause",
                ):
                    slow_query_demo_autoresearch.diagnose_case(paths, provider="claude")

    def test_score_case_value_records_accuracy_impact_and_value(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            case_paths = CasePaths(fake_root / "cases" / "case_0001")
            ensure_case_directories(case_paths)
            write_json(
                case_paths.proposal_json,
                {
                    "autoresearch_template_id": "template_q6_stale_stats",
                    "intended_root_causes": ["stale_statistics"],
                },
            )
            write_json(
                case_paths.metrics_json,
                {
                    "baseline": {"explain_analyze": {"execution_time_ms": 12.0}},
                    "degraded": {"explain_analyze": {"execution_time_ms": 72.0}},
                },
            )

            template_catalog = [
                {
                    "template_id": "template_q6_stale_stats",
                    "source_case_id": "case_seed_0007",
                    "baseline_id": "tpch_sf0_1_pg",
                    "target_query_id": "q6_discounted_revenue",
                    "atom": "stale_statistics",
                    "estimated_accuracy_prior": 0.10,
                    "estimated_impact_prior": 0.85,
                    "query_family_weight": 0.8,
                }
            ]

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root), patch.object(
                slow_query_demo_autoresearch, "REPO_ROOT", fake_root
            ):
                campaign_paths = slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="tpch_sf0_1_pg",
                )
                record = slow_query_demo_autoresearch.score_case_value(
                    campaign_paths,
                    case_paths,
                    verdict={"repair_pass": True, "speedup_ratio": 2.0},
                    judgement={"relevance": "partial", "diagnosis_pass": False},
                    template_catalog=template_catalog,
                )

            self.assertEqual(0.25, record["diagnosis_accuracy_score"])
            self.assertGreater(record["user_impact_score"], 0.0)
            self.assertGreater(record["value_score"], 0.0)
            self.assertEqual(1, len(campaign_paths.scored_cases_jsonl.read_text().splitlines()))

    def test_run_autoresearch_reports_downward_accuracy_and_upward_impact_trend(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            fake_root = Path(tmp_dir)
            campaign_paths = CampaignPaths(fake_root / "campaigns" / "campaign_alpha")

            generated = [
                {"template_id": "t1"},
                {"template_id": "t2"},
                {"template_id": "t3"},
            ]
            run_results = [
                {"case_id": "case_1001", "case_dir": str(fake_root / "cases" / "case_1001")},
                {"case_id": "case_1002", "case_dir": str(fake_root / "cases" / "case_1002")},
                {"case_id": "case_1003", "case_dir": str(fake_root / "cases" / "case_1003")},
            ]
            score_results = [
                {"case_id": "case_1001", "diagnosis_accuracy_score": 1.0, "user_impact_score": 20.0, "value_score": 0.0},
                {"case_id": "case_1002", "diagnosis_accuracy_score": 0.5, "user_impact_score": 40.0, "value_score": 20.0},
                {"case_id": "case_1003", "diagnosis_accuracy_score": 0.0, "user_impact_score": 80.0, "value_score": 80.0},
            ]

            with patch.object(slow_query_demo_loop, "REPO_ROOT", fake_root), patch.object(
                slow_query_demo_autoresearch, "REPO_ROOT", fake_root
            ):
                baseline_dir = fake_root / "baselines" / "tpch_sf0_1_pg"
                baseline_dir.mkdir(parents=True)
                write_json(
                    baseline_dir / "manifest.json",
                    {"baseline_id": "tpch_sf0_1_pg", "engine": "postgresql"},
                )
                slow_query_demo_loop.initialize_campaign(
                    campaign_id="campaign_alpha",
                    baseline_id="tpch_sf0_1_pg",
                )
                for item in run_results:
                    ensure_case_directories(CasePaths(Path(item["case_dir"])))

                with patch.object(
                    slow_query_demo_autoresearch,
                    "generate_candidate_from_templates",
                    side_effect=generated,
                ), patch.object(
                    slow_query_demo_loop,
                    "promote_candidate_mutations",
                    return_value={"proposal_path": "proposal.json", "scenario_dir": "scenario"},
                ), patch.object(
                    slow_query_demo_loop,
                    "run_case_once",
                    side_effect=run_results,
                ), patch.object(
                    slow_query_demo_autoresearch,
                    "diagnose_case",
                    side_effect=[{"case_id": "case_1001"}, {"case_id": "case_1002"}, {"case_id": "case_1003"}],
                ), patch.object(
                    slow_query_demo_loop,
                    "judge_case_once",
                    side_effect=[
                        {"case_id": "case_1001", "verifier": {"repair_pass": True}, "judge": {"relevance": "family_match", "diagnosis_pass": True, "repair_pass": True}},
                        {"case_id": "case_1002", "verifier": {"repair_pass": True}, "judge": {"relevance": "mechanism_related", "diagnosis_pass": True, "repair_pass": True}},
                        {"case_id": "case_1003", "verifier": {"repair_pass": True}, "judge": {"relevance": "unrelated", "diagnosis_pass": False, "repair_pass": True}},
                    ],
                ), patch.object(
                    slow_query_demo_autoresearch,
                    "score_case_value",
                    side_effect=score_results,
                ):
                    summary = slow_query_demo_autoresearch.run_autoresearch_campaign(
                        campaign_paths,
                        iterations=3,
                        min_value_score=10.0,
                    )

            self.assertEqual(3, summary["completed_iterations"])
            self.assertTrue(summary["trend"]["accuracy_down"])
            self.assertTrue(summary["trend"]["impact_up"])
            self.assertTrue(campaign_paths.autoresearch_runs_jsonl.exists())


if __name__ == "__main__":
    unittest.main()
