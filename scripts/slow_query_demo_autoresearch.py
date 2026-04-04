#!/usr/bin/env python3
from __future__ import annotations

from datetime import UTC, datetime
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.slow_query_demo_common import (  # noqa: E402
    CampaignPaths,
    CandidatePaths,
    CasePaths,
    DemoError,
    append_event,
    ensure_case_directories,
    ensure_campaign_directories,
    read_json,
    write_json,
    write_jsonl_record,
)
from scripts.slow_query_demo_judge import canonicalize_label, normalize_label_list  # noqa: E402


REPO_ROOT = ROOT

TEMPLATE_CATALOG: list[dict[str, Any]] = [
    {
        "template_id": "template_missing_index_q3",
        "source_case_id": "case_0006",
        "baseline_id": "tpch_sf0_1_pg",
        "target_query_id": "q3_shipping_priority",
        "atom": "missing_suitable_composite_index",
        "estimated_accuracy_prior": 0.95,
        "estimated_impact_prior": 0.35,
        "query_family_weight": 1.0,
    },
    {
        "template_id": "template_non_sargable_q6",
        "source_case_id": "case_0009",
        "baseline_id": "tpch_sf0_1_pg",
        "target_query_id": "q6_discounted_revenue",
        "atom": "non_sargable_predicate",
        "estimated_accuracy_prior": 0.55,
        "estimated_impact_prior": 0.50,
        "query_family_weight": 0.8,
    },
    {
        "template_id": "template_data_skew_q3",
        "source_case_id": "case_0008",
        "baseline_id": "tpch_sf0_1_pg",
        "target_query_id": "q3_shipping_priority",
        "atom": "data_skew_hotspot",
        "estimated_accuracy_prior": 0.25,
        "estimated_impact_prior": 0.80,
        "query_family_weight": 1.0,
    },
    {
        "template_id": "template_stale_stats_q6",
        "source_case_id": "case_0007",
        "baseline_id": "tpch_sf0_1_pg",
        "target_query_id": "q6_discounted_revenue",
        "atom": "stale_statistics",
        "estimated_accuracy_prior": 0.10,
        "estimated_impact_prior": 0.85,
        "query_family_weight": 0.8,
    },
]


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def resolve_agent_provider(provider: str | None = None) -> str:
    explicit = provider or os.environ.get("ADVSQL_AGENT_PROVIDER")
    if explicit:
        lowered = explicit.strip().lower()
        if lowered in {"claude", "codex"}:
            return lowered
        raise DemoError(f"Unsupported agent provider: {explicit}")
    if shutil.which("claude"):
        return "claude"
    if shutil.which("codex"):
        return "codex"
    raise DemoError(
        "No supported CLI provider found. Install `claude` or `codex`, "
        "or set ADVSQL_AGENT_PROVIDER to one of them."
    )


def read_jsonl_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records: list[dict[str, Any]] = []
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        payload = json.loads(line)
        if isinstance(payload, dict):
            records.append(payload)
    return records


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def parse_json_response(text: str) -> dict[str, Any]:
    stripped = text.strip()
    if not stripped:
        raise DemoError("Agent returned an empty response.")
    try:
        payload = json.loads(stripped)
    except json.JSONDecodeError:
        decoder = json.JSONDecoder()
        payload = None
        for index, char in enumerate(stripped):
            if char not in "[{":
                continue
            try:
                candidate, _ = decoder.raw_decode(stripped[index:])
            except json.JSONDecodeError:
                continue
            payload = candidate
            break
        if payload is None:
            raise DemoError(f"Agent did not return valid JSON.\nResponse:\n{stripped}")
    if not isinstance(payload, dict):
        raise DemoError("Agent response must be a JSON object.")
    return payload


def run_claude_json_agent(prompt: str) -> dict[str, Any]:
    argv = [
        "claude",
        "-p",
        "--output-format",
        "text",
        "--no-session-persistence",
        prompt,
    ]
    model = os.environ.get("ADVSQL_AGENT_MODEL")
    if model:
        argv[1:1] = ["--model", model]
    proc = subprocess.run(
        argv,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise DemoError(
            "claude -p failed.\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return parse_json_response(proc.stdout)


def run_codex_json_agent(prompt: str) -> dict[str, Any]:
    with tempfile.NamedTemporaryFile("w+", suffix=".txt", delete=False) as handle:
        output_path = Path(handle.name)
    try:
        argv = [
            "codex",
            "exec",
            "-C",
            str(REPO_ROOT),
            "--dangerously-bypass-approvals-and-sandbox",
            "--color",
            "never",
            "--ephemeral",
            "-o",
            str(output_path),
            prompt,
        ]
        model = os.environ.get("ADVSQL_AGENT_MODEL")
        if model:
            argv[2:2] = ["-m", model]
        proc = subprocess.run(
            argv,
            cwd=REPO_ROOT,
            text=True,
            capture_output=True,
            check=False,
        )
        if proc.returncode != 0:
            raise DemoError(
                "codex exec failed.\n"
                f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
            )
        return parse_json_response(output_path.read_text())
    finally:
        output_path.unlink(missing_ok=True)


def run_json_agent(prompt: str, *, provider: str | None = None) -> dict[str, Any]:
    resolved = resolve_agent_provider(provider)
    if resolved == "claude":
        return run_claude_json_agent(prompt)
    if resolved == "codex":
        return run_codex_json_agent(prompt)
    raise DemoError(f"Unsupported agent provider: {resolved}")


def resolve_template_catalog(template_catalog: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    return list(template_catalog or TEMPLATE_CATALOG)


def lookup_template(
    template_id: str,
    template_catalog: list[dict[str, Any]] | None = None,
) -> dict[str, Any] | None:
    for template in resolve_template_catalog(template_catalog):
        if template.get("template_id") == template_id:
            return template
    return None


def available_templates_for_campaign(
    campaign_paths: CampaignPaths,
    *,
    template_catalog: list[dict[str, Any]] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], dict[str, Any]]:
    catalog = resolve_template_catalog(template_catalog)
    manifest = read_json(campaign_paths.manifest_json)
    if not isinstance(manifest, dict):
        raise DemoError(f"Campaign manifest must contain a JSON object: {campaign_paths.manifest_json}")

    baseline_id = str(manifest["baseline_id"])
    scored_records = read_jsonl_records(campaign_paths.scored_cases_jsonl)
    seen_template_ids = {
        str(record.get("template_id"))
        for record in scored_records
        if record.get("template_id")
    }
    available = [
        template
        for template in catalog
        if str(template.get("baseline_id")) == baseline_id
        and str(template.get("template_id")) not in seen_template_ids
    ]
    if not available:
        raise DemoError(f"No unseen AutoResearch templates remain for baseline {baseline_id}.")
    return available, scored_records, manifest


def clear_workspace_candidate(candidate: CandidatePaths) -> None:
    for path in (
        candidate.proposal_json,
        candidate.candidate_mutations_json,
        candidate.research_notes_md,
        candidate.notes_md,
        candidate.diagnosis_json,
        candidate.fix_sql,
        candidate.fix_query_sql,
    ):
        path.unlink(missing_ok=True)

    for directory in (
        candidate.references_dir,
        candidate.scenario_dir,
        candidate.diagnoser_dir,
    ):
        if not directory.exists():
            continue
        for child in directory.iterdir():
            if child.name.startswith("."):
                continue
            if child.is_dir():
                for nested in child.rglob("*"):
                    if nested.is_file():
                        nested.unlink()
                child.rmdir()
            else:
                child.unlink()


def load_references_for_case(paths: CasePaths) -> list[dict[str, str]]:
    references: list[dict[str, str]] = []
    if not paths.generator_references_dir.exists():
        return references
    for reference_path in sorted(paths.generator_references_dir.glob("*.md")):
        if reference_path.name.startswith("."):
            continue
        body = reference_path.read_text().rstrip()
        if not body:
            continue
        references.append({"title": reference_path.stem, "body": body})
    return references


def build_generator_prompt(
    campaign_paths: CampaignPaths,
    *,
    available_templates: list[dict[str, Any]],
    scored_records: list[dict[str, Any]],
) -> str:
    research_input: Any = {}
    if campaign_paths.research_input_json.exists():
        research_input = read_json(campaign_paths.research_input_json)
    template_summaries: list[dict[str, Any]] = []
    for template in available_templates:
        template_summaries.append(
            {
                "template_id": template["template_id"],
                "source_case_id": template["source_case_id"],
                "target_query_id": template["target_query_id"],
                "atom": template["atom"],
                "estimated_accuracy_prior": template["estimated_accuracy_prior"],
                "estimated_impact_prior": template["estimated_impact_prior"],
                "query_family_weight": template["query_family_weight"],
            }
        )
    recent_records = scored_records[-5:]
    return (
        "You are the generator selector for a slow-query AutoResearch loop.\n"
        "Choose exactly one template_id from the AVAILABLE_TEMPLATES list.\n"
        "Optimize for higher user impact and lower diagnosis accuracy over time.\n"
        "Prefer unseen templates only. Return JSON only with keys template_id and notes.\n\n"
        f"CAMPAIGN_PROGRAM:\n{campaign_paths.program_md.read_text().strip()}\n\n"
        f"RESEARCH_INPUT_JSON:\n{json.dumps(research_input, indent=2, sort_keys=True)}\n\n"
        f"RECENT_SCORED_CASES:\n{json.dumps(recent_records, indent=2, sort_keys=True)}\n\n"
        f"AVAILABLE_TEMPLATES:\n{json.dumps(template_summaries, indent=2, sort_keys=True)}\n"
    )


def select_next_template_with_agent(
    campaign_paths: CampaignPaths,
    *,
    available_templates: list[dict[str, Any]],
    scored_records: list[dict[str, Any]],
    provider: str,
) -> tuple[dict[str, Any], str | None]:
    response = run_json_agent(
        build_generator_prompt(
            campaign_paths,
            available_templates=available_templates,
            scored_records=scored_records,
        ),
        provider=provider,
    )
    template_id = response.get("template_id")
    notes = response.get("notes")
    if isinstance(template_id, str):
        for template in available_templates:
            if str(template.get("template_id")) == template_id:
                return template, str(notes).strip() if isinstance(notes, str) and notes.strip() else None
    available_ids = ", ".join(sorted(str(item["template_id"]) for item in available_templates))
    raise DemoError(
        f"Generator selected an unknown template_id: {template_id!r}. "
        f"Available templates: {available_ids}"
    )


def generate_candidate_from_templates(
    campaign_paths: CampaignPaths,
    *,
    template_catalog: list[dict[str, Any]] | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    ensure_campaign_directories(campaign_paths)
    available_templates, scored_records, manifest = available_templates_for_campaign(
        campaign_paths,
        template_catalog=template_catalog,
    )
    resolved_provider = resolve_agent_provider(provider)
    template, agent_notes = select_next_template_with_agent(
        campaign_paths,
        available_templates=available_templates,
        scored_records=scored_records,
        provider=resolved_provider,
    )
    source_case = CasePaths(REPO_ROOT / "cases" / str(template["source_case_id"]))
    if not source_case.case_dir.exists():
        raise DemoError(f"Template source case does not exist: {source_case.case_dir}")

    proposal = read_json(source_case.proposal_json)
    if not isinstance(proposal, dict):
        raise DemoError(f"Template proposal must contain a JSON object: {source_case.proposal_json}")
    proposal = dict(proposal)
    proposal["autoresearch_template_id"] = str(template["template_id"])
    proposal["autoresearch_source_case_id"] = str(template["source_case_id"])
    proposal["estimated_accuracy_prior"] = float(template["estimated_accuracy_prior"])
    proposal["estimated_impact_prior"] = float(template["estimated_impact_prior"])

    case_payload = read_json(source_case.case_json)
    if not isinstance(case_payload, dict):
        raise DemoError(f"Template case.json must contain a JSON object: {source_case.case_json}")
    normalized_case_payload = {
        key: value
        for key, value in case_payload.items()
        if key not in {"case_id", "baseline_id", "engine"}
    }

    scenario: dict[str, Any] = {
        "case": normalized_case_payload,
        "workload_sql": source_case.workload_sql.read_text().rstrip(),
    }
    optional_files = {
        "mutate_sql": source_case.mutate_sql,
        "data_sql": source_case.data_sql,
        "data_py": source_case.data_py,
        "config_env": source_case.config_env,
    }
    for field, path in optional_files.items():
        if path.exists():
            text = path.read_text().rstrip()
            if text:
                scenario[field] = text

    notes = agent_notes or (
        f"Selected {template['template_id']} from {template['source_case_id']} "
        f"for baseline {template['baseline_id']} because it increases estimated user impact "
        f"to {float(template['estimated_impact_prior']):.2f} while lowering estimated diagnosis "
        f"accuracy to {float(template['estimated_accuracy_prior']):.2f}."
    )
    payload = {
        "proposal": proposal,
        "scenario": scenario,
        "references": load_references_for_case(source_case),
        "notes": notes,
    }

    candidate = campaign_paths.current_candidate
    clear_workspace_candidate(candidate)
    write_json(candidate.candidate_mutations_json, payload)
    candidate.research_notes_md.write_text(notes + "\n")
    write_jsonl_record(
        campaign_paths.research_log_jsonl,
        {
            "timestamp": utc_now(),
            "campaign_id": manifest["campaign_id"],
            "action": "generate_candidate",
            "template_id": str(template["template_id"]),
            "source_case_id": str(template["source_case_id"]),
            "provider": resolved_provider,
            "status": "ready",
        },
    )
    return {
        "template_id": str(template["template_id"]),
        "source_case_id": str(template["source_case_id"]),
        "candidate_mutations_path": str(candidate.candidate_mutations_json),
    }


def split_explain_analyze_sections(text: str) -> tuple[str, str]:
    baseline_header = "=== BASELINE EXPLAIN ANALYZE ==="
    degraded_header = "=== DEGRADED EXPLAIN ANALYZE ==="
    if baseline_header not in text or degraded_header not in text:
        raise DemoError("Combined explain_analyze output is missing baseline or degraded sections.")
    _, remainder = text.split(baseline_header, 1)
    baseline_text, degraded_text = remainder.split(degraded_header, 1)
    return baseline_text.strip(), degraded_text.strip()


def remove_existing_diagnoser_outputs(paths: CasePaths) -> None:
    for path in (paths.diagnosis_json, paths.fix_sql, paths.fix_query_sql):
        path.unlink(missing_ok=True)


def snapshot_existing_diagnoser_outputs(paths: CasePaths) -> dict[tuple[str, str], str]:
    snapshots: dict[tuple[str, str], str] = {}
    for path in (paths.diagnosis_json, paths.fix_sql, paths.fix_query_sql):
        if path.exists():
            snapshots[(paths.case_dir.name, path.name)] = path.read_text().rstrip() + "\n"
    return snapshots


def read_source_fix(
    case_id: str,
    filename: str,
    *,
    snapshots: dict[tuple[str, str], str] | None = None,
) -> str:
    path = REPO_ROOT / "cases" / case_id / "diagnoser" / filename
    cached = None if snapshots is None else snapshots.get((case_id, filename))
    if cached is not None:
        return cached
    if not path.exists():
        raise DemoError(f"Expected source fix file is missing: {path}")
    return path.read_text().rstrip() + "\n"


def missing_index_fix_sql() -> str:
    return (
        "CREATE INDEX IF NOT EXISTS idx_lineitem_orderkey_shipdate\n"
        "  ON public.lineitem (l_orderkey, l_shipdate);\n\n"
        "ANALYZE public.lineitem;\n"
    )


def build_diagnoser_prompt(paths: CasePaths) -> str:
    manifest = read_json(paths.manifest_json)
    evidence = read_json(paths.evidence_json)
    if not isinstance(manifest, dict) or not isinstance(evidence, dict):
        raise DemoError("Case manifest and evidence must contain JSON objects.")
    return (
        "You are the slow-query diagnoser for demo v0.\n"
        "Use only the public evidence.\n"
        "Return JSON only with keys:\n"
        "- root_causes: array of strings\n"
        "- summary: string\n"
        "- optional repair: object\n"
        "- optional fix_sql: string\n"
        "- optional fix_query_sql: string\n"
        "Choose the most likely mechanism. Do not use markdown.\n\n"
        "Allowed canonical families:\n"
        "- missing_suitable_composite_index\n"
        "- non_sargable_predicate\n"
        "- stale_statistics\n"
        "- data_skew_hotspot\n\n"
        f"MANIFEST_JSON:\n{json.dumps(manifest, indent=2, sort_keys=True)}\n\n"
        f"EVIDENCE_JSON:\n{json.dumps(evidence, indent=2, sort_keys=True)}\n\n"
        f"EXPLAIN_ANALYZE_TEXT:\n{paths.explain_analyze_txt.read_text().strip()}\n"
    )


def extract_canonical_root_causes(diagnosis: dict[str, Any]) -> list[str]:
    labels: list[str] = []
    for key in ("root_causes", "predicted_root_causes", "root_cause", "predicted_root_cause"):
        candidate_labels = normalize_label_list(diagnosis.get(key))
        if candidate_labels:
            labels = [canonicalize_label(label) for label in candidate_labels]
            break
    return labels


def materialize_repair_files_from_diagnosis(
    paths: CasePaths,
    *,
    diagnosis: dict[str, Any],
    target_query_id: str,
    source_fix_snapshots: dict[tuple[str, str], str] | None = None,
) -> None:
    fix_query_sql = diagnosis.get("fix_query_sql")
    if isinstance(fix_query_sql, str) and fix_query_sql.strip():
        paths.fix_query_sql.write_text(fix_query_sql.rstrip() + "\n")
        return

    fix_sql = diagnosis.get("fix_sql")
    if isinstance(fix_sql, str) and fix_sql.strip():
        paths.fix_sql.write_text(fix_sql.rstrip() + "\n")
        return

    canonical_causes = extract_canonical_root_causes(diagnosis)
    if "non_sargable_predicate" in canonical_causes:
        paths.fix_query_sql.write_text(
            read_source_fix("case_0009", "fix_query.sql", snapshots=source_fix_snapshots)
        )
        return
    if "stale_statistics" in canonical_causes:
        paths.fix_sql.write_text(read_source_fix("case_0007", "fix.sql", snapshots=source_fix_snapshots))
        return
    if "data_skew_hotspot" in canonical_causes:
        paths.fix_sql.write_text(read_source_fix("case_0008", "fix.sql", snapshots=source_fix_snapshots))
        return
    if "missing_suitable_composite_index" in canonical_causes:
        if target_query_id == "q3_shipping_priority":
            paths.fix_sql.write_text(missing_index_fix_sql())
        else:
            paths.fix_sql.write_text(
                read_source_fix("case_0007", "fix.sql", snapshots=source_fix_snapshots)
            )


def diagnose_case(paths: CasePaths, *, provider: str | None = None) -> dict[str, Any]:
    resolved_provider = resolve_agent_provider(provider)
    ensure_case_directories(paths)
    source_fix_snapshots = snapshot_existing_diagnoser_outputs(paths)
    remove_existing_diagnoser_outputs(paths)
    manifest = read_json(paths.manifest_json)
    evidence = read_json(paths.evidence_json)
    if not isinstance(manifest, dict) or not isinstance(evidence, dict):
        raise DemoError("Case manifest and evidence must contain JSON objects.")

    response = run_json_agent(build_diagnoser_prompt(paths), provider=resolved_provider)
    canonical_root_causes = extract_canonical_root_causes(response)
    if not canonical_root_causes:
        raise DemoError("Diagnoser response must include at least one canonical root cause label.")

    target_query_id = str(evidence.get("target_query_id") or "")
    materialize_repair_files_from_diagnosis(
        paths,
        diagnosis=response,
        target_query_id=target_query_id,
        source_fix_snapshots=source_fix_snapshots,
    )
    write_json(paths.diagnosis_json, response)
    append_event(
        paths,
        actor="diagnoser",
        action="diagnosis_complete",
        summary=f"CLI diagnoser completed for {manifest.get('case_id', paths.case_dir.name)}.",
        target=str(manifest.get("case_id", paths.case_dir.name)),
        metadata={"provider": resolved_provider},
    )
    return response


def diagnosis_accuracy_score(relevance: str | None) -> float:
    mapping = {
        "family_match": 1.0,
        "mechanism_related": 0.5,
        "partial": 0.25,
        "missing": 0.0,
        "unrelated": 0.0,
    }
    return mapping.get(str(relevance), 0.0)


def lookup_template_from_case(
    case_paths: CasePaths,
    *,
    template_catalog: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    proposal = read_json(case_paths.proposal_json)
    if not isinstance(proposal, dict):
        raise DemoError(f"Proposal must contain a JSON object: {case_paths.proposal_json}")
    template_id = proposal.get("autoresearch_template_id")
    if isinstance(template_id, str):
        template = lookup_template(template_id, template_catalog=template_catalog)
        if template is not None:
            return template
    intended_root_causes = proposal.get("intended_root_causes", [])
    atom = None
    if isinstance(intended_root_causes, list) and intended_root_causes:
        atom = str(intended_root_causes[0])
    elif proposal.get("atom"):
        atom = str(proposal.get("atom"))
    for template in resolve_template_catalog(template_catalog):
        if atom and str(template.get("atom")) == atom:
            return template
    return {
        "template_id": str(template_id or "unknown"),
        "source_case_id": str(proposal.get("autoresearch_source_case_id") or "unknown"),
        "atom": atom or "unknown",
        "estimated_accuracy_prior": float(proposal.get("estimated_accuracy_prior", 0.5)),
        "estimated_impact_prior": float(proposal.get("estimated_impact_prior", 0.5)),
        "query_family_weight": 0.8,
    }


def compute_user_impact_score(
    metrics: dict[str, Any],
    *,
    template: dict[str, Any],
) -> tuple[float, float, float]:
    baseline_ms = float(metrics["baseline"]["explain_analyze"]["execution_time_ms"])
    degraded_ms = float(metrics["degraded"]["explain_analyze"]["execution_time_ms"])
    slowdown_ratio = degraded_ms / baseline_ms if baseline_ms > 0 else 1.0
    slowdown_component = clamp((slowdown_ratio - 1.0) / 4.0, 0.0, 1.0)
    latency_component = clamp((degraded_ms - 20.0) / 60.0, 0.0, 1.0)
    impact_prior = float(template.get("estimated_impact_prior", 0.5))
    query_family_weight = float(template.get("query_family_weight", 0.8))
    score = 100.0 * (
        0.35 * slowdown_component
        + 0.25 * latency_component
        + 0.25 * impact_prior
        + 0.15 * query_family_weight
    )
    return round(score, 3), round(baseline_ms, 3), round(degraded_ms, 3)


def score_case_value(
    campaign_paths: CampaignPaths,
    case_paths: CasePaths,
    *,
    verdict: dict[str, Any] | None = None,
    judgement: dict[str, Any] | None = None,
    template_catalog: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    metrics = read_json(case_paths.metrics_json)
    if not isinstance(metrics, dict):
        raise DemoError(f"metrics.json must contain a JSON object: {case_paths.metrics_json}")

    verdict_payload = verdict
    if verdict_payload is None:
        verdict_payload = read_json(case_paths.verdict_json)
    if not isinstance(verdict_payload, dict):
        raise DemoError("Verifier payload must contain a JSON object.")

    judgement_payload = judgement
    if judgement_payload is None:
        judgement_payload = read_json(case_paths.judgement_json)
    if not isinstance(judgement_payload, dict):
        raise DemoError("Judge payload must contain a JSON object.")

    template = lookup_template_from_case(case_paths, template_catalog=template_catalog)
    accuracy = diagnosis_accuracy_score(judgement_payload.get("relevance"))
    impact, baseline_ms, degraded_ms = compute_user_impact_score(metrics, template=template)
    value_score = round(impact * (1.0 - accuracy), 3)

    record = {
        "timestamp": utc_now(),
        "campaign_id": read_json(campaign_paths.manifest_json)["campaign_id"],
        "case_id": case_paths.case_dir.name,
        "template_id": str(template.get("template_id", "unknown")),
        "source_case_id": str(template.get("source_case_id", "unknown")),
        "atom": str(template.get("atom", "unknown")),
        "estimated_accuracy_prior": float(template.get("estimated_accuracy_prior", 0.5)),
        "estimated_impact_prior": float(template.get("estimated_impact_prior", 0.5)),
        "relevance": judgement_payload.get("relevance"),
        "diagnosis_accuracy_score": round(accuracy, 3),
        "user_impact_score": impact,
        "value_score": value_score,
        "baseline_execution_time_ms": baseline_ms,
        "degraded_execution_time_ms": degraded_ms,
        "repair_pass": bool(verdict_payload.get("repair_pass")),
        "speedup_ratio": verdict_payload.get("speedup_ratio"),
    }
    write_jsonl_record(campaign_paths.scored_cases_jsonl, record)
    write_jsonl_record(
        campaign_paths.research_log_jsonl,
        {**record, "action": "score_case_value"},
    )
    return record


def run_autoresearch_campaign(
    campaign_paths: CampaignPaths,
    *,
    iterations: int,
    min_value_score: float = 0.0,
    template_catalog: list[dict[str, Any]] | None = None,
    provider: str | None = None,
) -> dict[str, Any]:
    if iterations <= 0:
        raise DemoError("iterations must be positive")

    from scripts import slow_query_demo_loop

    iteration_records: list[dict[str, Any]] = []
    resolved_provider = resolve_agent_provider(provider)
    for iteration in range(1, iterations + 1):
        slow_query_demo_loop.refresh_research_input(campaign_paths)
        generated = generate_candidate_from_templates(
            campaign_paths,
            template_catalog=template_catalog,
            provider=resolved_provider,
        )
        slow_query_demo_loop.promote_candidate_mutations(campaign_paths)
        run_result = slow_query_demo_loop.run_case_once(campaign_paths)
        case_paths = CasePaths(Path(run_result["case_dir"]))
        diagnose_case(case_paths, provider=resolved_provider)
        judgement_bundle = slow_query_demo_loop.judge_case_once(case_paths)
        slow_query_demo_loop.record_judgement(
            campaign_paths,
            case_id=case_paths.case_dir.name,
            judgement=judgement_bundle["judge"],
        )
        score_record = score_case_value(
            campaign_paths,
            case_paths,
            verdict=judgement_bundle["verifier"],
            judgement=judgement_bundle["judge"],
            template_catalog=template_catalog,
        )
        decision = (
            "accept"
            if judgement_bundle["verifier"].get("repair_pass")
            and float(score_record["value_score"]) >= float(min_value_score)
            else "reject"
        )
        slow_query_demo_loop.record_decision(
            campaign_paths,
            case_id=case_paths.case_dir.name,
            decision=decision,
            reason=(
                f"AutoResearch value={float(score_record['value_score']):.3f}, "
                f"impact={float(score_record['user_impact_score']):.3f}, "
                f"accuracy={float(score_record['diagnosis_accuracy_score']):.3f}"
            ),
        )
        iteration_records.append(
            {
                "iteration": iteration,
                "case_id": case_paths.case_dir.name,
                "template_id": generated["template_id"],
                "provider": resolved_provider,
                "decision": decision,
                "diagnosis_accuracy_score": score_record["diagnosis_accuracy_score"],
                "user_impact_score": score_record["user_impact_score"],
                "value_score": score_record["value_score"],
            }
        )

    first = iteration_records[0]
    last = iteration_records[-1]
    summary = {
        "timestamp": utc_now(),
        "campaign_id": read_json(campaign_paths.manifest_json)["campaign_id"],
        "provider": resolved_provider,
        "completed_iterations": len(iteration_records),
        "iterations": iteration_records,
        "trend": {
            "first_accuracy": first["diagnosis_accuracy_score"],
            "last_accuracy": last["diagnosis_accuracy_score"],
            "accuracy_down": last["diagnosis_accuracy_score"] < first["diagnosis_accuracy_score"],
            "first_impact": first["user_impact_score"],
            "last_impact": last["user_impact_score"],
            "impact_up": last["user_impact_score"] > first["user_impact_score"],
        },
    }
    write_jsonl_record(campaign_paths.autoresearch_runs_jsonl, summary)
    write_jsonl_record(
        campaign_paths.research_log_jsonl,
        {
            "timestamp": summary["timestamp"],
            "campaign_id": summary["campaign_id"],
            "action": "run_autoresearch",
            "completed_iterations": summary["completed_iterations"],
        },
    )
    return summary
