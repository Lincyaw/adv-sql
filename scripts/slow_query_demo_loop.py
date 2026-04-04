#!/usr/bin/env python3
from __future__ import annotations

import argparse
from datetime import UTC, datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.slow_query_demo_common import (  # noqa: E402
    CampaignPaths,
    CasePaths,
    CandidatePaths,
    DemoError,
    ROOT as REPO_ROOT,
    copy_path,
    ensure_campaign_directories,
    ensure_case_directories,
    next_case_id,
    read_json,
    resolve_case_paths,
    resolve_campaign_paths,
    write_json,
    write_jsonl_record,
)
from scripts.slow_query_demo_autoresearch import (  # noqa: E402
    diagnose_case,
    generate_candidate_from_templates,
    run_autoresearch_campaign,
    score_case_value,
)
from scripts.slow_query_demo_campaign_views import materialize_research_view  # noqa: E402
from scripts.slow_query_demo_role_views import materialize_role_views  # noqa: E402


PROGRAM_TEMPLATE = """# Campaign Program

## Objective
Describe the slow-query research objective in plain English.

## Baseline
- benchmark family:
- target baseline:
- preferred query families:

## Atomic Root Causes
- allowed atoms:
- priority atoms:

## Constraints
- keep query semantics unchanged
- prefer pure single-atom cases
- do not modify the evaluation kernel

## Acceptance Policy
- case must materialize into a real slowdown
- case should stay attributable to the intended atom
- case should admit a semantics-preserving repair
"""

RESEARCH_PROMPT_TEMPLATE = """# Research Phase

Use `workspace/research_input.json` plus the generator knowledge base to produce:

- `workspace/current_candidate/research_notes.md`
- `workspace/current_candidate/candidate_mutations.json`
- `workspace/current_candidate/proposal.json`
- `workspace/current_candidate/scenario/case.json`
- `workspace/current_candidate/scenario/workload.sql`
- optional `workspace/current_candidate/scenario/mutate.sql`
- optional `workspace/current_candidate/references/*.md`

Stay within the campaign program and prefer pure single-atom candidates.
"""


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


def campaign_root() -> Path:
    return REPO_ROOT / "campaigns"


def initialize_campaign(
    *,
    campaign_id: str,
    baseline_id: str,
    engine: str = "postgresql",
) -> CampaignPaths:
    paths = CampaignPaths(campaign_root() / campaign_id)
    ensure_campaign_directories(paths)

    manifest_payload = {
        "campaign_id": campaign_id,
        "baseline_id": baseline_id,
        "engine": engine,
        "status": "active",
        "created_at": utc_now(),
    }
    if not paths.manifest_json.exists():
        write_json(paths.manifest_json, manifest_payload)
    if not paths.program_md.exists():
        paths.program_md.write_text(PROGRAM_TEMPLATE)
    researcher_prompt = paths.workspace_dir / "research_prompt.md"
    if not researcher_prompt.exists():
        researcher_prompt.write_text(RESEARCH_PROMPT_TEMPLATE)
    for jsonl_path in (
        paths.research_log_jsonl,
        paths.accepted_cases_jsonl,
        paths.rejected_cases_jsonl,
        paths.judged_cases_jsonl,
        paths.scored_cases_jsonl,
        paths.autoresearch_runs_jsonl,
    ):
        if not jsonl_path.exists():
            jsonl_path.write_text("")
    return paths


def load_campaign_manifest(paths: CampaignPaths) -> dict[str, Any]:
    data = read_json(paths.manifest_json)
    if not isinstance(data, dict):
        raise DemoError(f"Campaign manifest must contain a JSON object: {paths.manifest_json}")
    return data


def tail_jsonl(path: Path, limit: int = 10) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return [record for record in records[-limit:] if isinstance(record, dict)]


def load_baseline_manifest(baseline_id: str) -> dict[str, Any]:
    baseline_manifest_path = REPO_ROOT / "baselines" / baseline_id / "manifest.json"
    data = read_json(baseline_manifest_path)
    if not isinstance(data, dict):
        raise DemoError(f"Baseline manifest must contain a JSON object: {baseline_manifest_path}")
    return data


def refresh_research_input(campaign_paths: CampaignPaths) -> dict[str, Any]:
    ensure_campaign_directories(campaign_paths)
    manifest = load_campaign_manifest(campaign_paths)
    baseline_id = str(manifest["baseline_id"])
    payload = {
        "campaign": manifest,
        "program_markdown": campaign_paths.program_md.read_text(),
        "baseline_manifest": load_baseline_manifest(baseline_id),
        "generator_knowledge_paths": [
            "knowledge/generator/atomic_root_causes.md",
            "knowledge/generator/benchmark_baselines.md",
            "knowledge/generator/prompt.md",
        ],
        "memory": {
            "recent_research_events": tail_jsonl(campaign_paths.research_log_jsonl),
            "recent_accepted_cases": tail_jsonl(campaign_paths.accepted_cases_jsonl),
            "recent_rejected_cases": tail_jsonl(campaign_paths.rejected_cases_jsonl),
            "recent_judged_cases": tail_jsonl(campaign_paths.judged_cases_jsonl),
            "recent_scored_cases": tail_jsonl(campaign_paths.scored_cases_jsonl),
            "recent_autoresearch_runs": tail_jsonl(campaign_paths.autoresearch_runs_jsonl, limit=5),
        },
    }
    write_json(campaign_paths.research_input_json, payload)
    write_jsonl_record(
        campaign_paths.research_log_jsonl,
        {
            "timestamp": utc_now(),
            "campaign_id": manifest["campaign_id"],
            "action": "refresh_research_input",
            "status": "ready",
        },
    )
    return payload


def ensure_candidate_ready(paths: CampaignPaths) -> None:
    candidate = paths.current_candidate
    if not candidate.proposal_json.exists():
        raise DemoError(
            "workspace/current_candidate/proposal.json is missing. "
            "Populate the current candidate before staging."
        )
    case_json = candidate.scenario_dir / "case.json"
    workload_sql = candidate.scenario_dir / "workload.sql"
    if not case_json.exists():
        raise DemoError("workspace/current_candidate/scenario/case.json is missing.")
    if not workload_sql.exists():
        raise DemoError("workspace/current_candidate/scenario/workload.sql is missing.")


def clear_candidate_optional_outputs(candidate: CandidatePaths) -> None:
    for filename in ("mutate.sql", "data.sql", "data.py", "config.env"):
        path = candidate.scenario_dir / filename
        if path.exists():
            path.unlink()
    for note_path in (candidate.research_notes_md, candidate.notes_md):
        if note_path.exists():
            note_path.unlink()
    if candidate.references_dir.exists():
        for child in candidate.references_dir.iterdir():
            if child.name.startswith("."):
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()
    if candidate.diagnoser_dir.exists():
        for child in candidate.diagnoser_dir.iterdir():
            if child.name.startswith("."):
                continue
            if child.is_dir():
                shutil.rmtree(child)
            else:
                child.unlink()


def promote_candidate_mutations(campaign_paths: CampaignPaths) -> dict[str, Any]:
    candidate = campaign_paths.current_candidate
    if not candidate.candidate_mutations_json.exists():
        raise DemoError(
            "workspace/current_candidate/candidate_mutations.json is missing. "
            "A research step should write it before promotion."
        )
    payload = read_json(candidate.candidate_mutations_json)
    if not isinstance(payload, dict):
        raise DemoError(
            "candidate_mutations.json must contain a JSON object with proposal and scenario content."
        )

    proposal = payload.get("proposal")
    scenario = payload.get("scenario")
    references = payload.get("references", [])
    notes = payload.get("notes")
    if not isinstance(proposal, dict) or not isinstance(scenario, dict):
        raise DemoError("candidate_mutations.json must define both 'proposal' and 'scenario' objects.")

    clear_candidate_optional_outputs(candidate)
    write_json(candidate.proposal_json, proposal)
    scenario_dir = candidate.scenario_dir
    case_payload = scenario.get("case")
    workload_sql = scenario.get("workload_sql")
    if not isinstance(case_payload, dict) or not isinstance(workload_sql, str) or not workload_sql.strip():
        raise DemoError("candidate_mutations.json scenario must include 'case' and non-empty 'workload_sql'.")
    write_json(scenario_dir / "case.json", case_payload)
    (scenario_dir / "workload.sql").write_text(workload_sql.rstrip() + "\n")

    optional_text_fields = {
        "mutate_sql": "mutate.sql",
        "data_sql": "data.sql",
        "data_py": "data.py",
        "config_env": "config.env",
    }
    for field, filename in optional_text_fields.items():
        value = scenario.get(field)
        if isinstance(value, str) and value.strip():
            (scenario_dir / filename).write_text(value.rstrip() + "\n")

    if isinstance(notes, str) and notes.strip():
        candidate.research_notes_md.write_text(notes.rstrip() + "\n")
        candidate.notes_md.write_text(notes.rstrip() + "\n")
    if isinstance(references, list):
        for index, reference in enumerate(references, start=1):
            if not isinstance(reference, dict):
                continue
            title = str(reference.get("title") or f"reference_{index}").strip().lower().replace(" ", "_")
            filename = re.sub(r"[^a-z0-9_]+", "_", title).strip("_") or f"reference_{index}"
            body = str(reference.get("body") or "").rstrip()
            if body:
                (candidate.references_dir / f"{filename}.md").write_text(body + "\n")

    record = {
        "timestamp": utc_now(),
        "campaign_id": load_campaign_manifest(campaign_paths)["campaign_id"],
        "action": "promote_candidate_mutations",
        "status": "ready",
    }
    write_jsonl_record(campaign_paths.research_log_jsonl, record)
    return {
        "proposal_path": str(candidate.proposal_json),
        "scenario_dir": str(candidate.scenario_dir),
    }


def prepare_staged_case_json(
    *,
    source_path: Path,
    destination_path: Path,
    case_id: str,
    baseline_id: str,
    engine: str,
) -> None:
    payload = read_json(source_path)
    if not isinstance(payload, dict):
        raise DemoError(f"Candidate case.json must contain a JSON object: {source_path}")
    payload["case_id"] = case_id
    payload["baseline_id"] = baseline_id
    payload["engine"] = engine
    write_json(destination_path, payload)


def stage_current_candidate(
    campaign_paths: CampaignPaths,
    *,
    case_id: str | None = None,
) -> CasePaths:
    ensure_campaign_directories(campaign_paths)
    ensure_candidate_ready(campaign_paths)
    campaign_manifest = load_campaign_manifest(campaign_paths)

    resolved_case_id = case_id or next_case_id()
    case_dir = REPO_ROOT / "cases" / resolved_case_id
    if case_dir.exists():
        raise DemoError(f"Target case directory already exists: {case_dir}")
    case_paths = CasePaths(case_dir=case_dir)
    ensure_case_directories(case_paths)

    baseline_id = str(campaign_manifest["baseline_id"])
    engine = str(campaign_manifest.get("engine", "postgresql"))
    case_manifest = {
        "case_id": resolved_case_id,
        "baseline_id": baseline_id,
        "engine": engine,
        "status": "draft",
        "campaign_id": campaign_manifest["campaign_id"],
        "created_at": utc_now(),
    }
    write_json(case_paths.manifest_json, case_manifest)

    candidate = campaign_paths.current_candidate
    copy_path(candidate.proposal_json, case_paths.proposal_json)
    if candidate.references_dir.exists():
        copy_path(candidate.references_dir, case_paths.generator_references_dir)
    if candidate.research_notes_md.exists():
        copy_path(candidate.research_notes_md, case_paths.generator_dir / "research_notes.md")
    if candidate.notes_md.exists():
        copy_path(candidate.notes_md, case_paths.generator_dir / "notes.md")
    if candidate.candidate_mutations_json.exists():
        copy_path(
            candidate.candidate_mutations_json,
            case_paths.generator_dir / "candidate_mutations.json",
        )
    if candidate.diagnoser_dir.exists():
        if candidate.diagnosis_json.exists():
            copy_path(candidate.diagnosis_json, case_paths.diagnosis_json)
        if candidate.fix_sql.exists():
            copy_path(candidate.fix_sql, case_paths.fix_sql)
        if candidate.fix_query_sql.exists():
            copy_path(candidate.fix_query_sql, case_paths.fix_query_sql)
    if candidate.scenario_dir.exists():
        copy_path(candidate.scenario_dir, case_paths.scenario_dir)
    prepare_staged_case_json(
        source_path=candidate.scenario_dir / "case.json",
        destination_path=case_paths.case_json,
        case_id=resolved_case_id,
        baseline_id=baseline_id,
        engine=engine,
    )

    stage_record = {
        "timestamp": utc_now(),
        "campaign_id": campaign_manifest["campaign_id"],
        "case_id": resolved_case_id,
        "baseline_id": baseline_id,
        "action": "stage_current_candidate",
        "status": "staged",
    }
    write_jsonl_record(campaign_paths.research_log_jsonl, stage_record)
    write_jsonl_record(case_paths.events_jsonl, stage_record)
    return case_paths


def run_case_once(
    campaign_paths: CampaignPaths,
    *,
    case_id: str | None = None,
) -> dict[str, Any]:
    case_paths = stage_current_candidate(campaign_paths, case_id=case_id)
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "scripts" / "slow_query_demo_run.py"), str(case_paths.case_dir)],
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise DemoError(
            f"slow_query_demo_run.py failed for {case_paths.case_dir}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    role_view_root = campaign_paths.role_views_dir / case_paths.case_dir.name
    materialize_role_views(str(case_paths.case_dir), role_view_root)
    run_summary = json.loads(proc.stdout)
    memory_record = {
        "timestamp": utc_now(),
        "campaign_id": load_campaign_manifest(campaign_paths)["campaign_id"],
        "case_id": case_paths.case_dir.name,
        "action": "run_once",
        "status": "materialized",
        "role_view_root": str(role_view_root.relative_to(REPO_ROOT)),
    }
    write_jsonl_record(campaign_paths.research_log_jsonl, memory_record)
    return {
        "case_id": case_paths.case_dir.name,
        "case_dir": str(case_paths.case_dir),
        "role_view_root": str(role_view_root),
        "run_summary": run_summary,
    }


def run_subprocess_json(argv: list[str]) -> dict[str, Any]:
    proc = subprocess.run(
        argv,
        cwd=REPO_ROOT,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode not in (0, 2):
        raise DemoError(
            f"Subprocess failed: {' '.join(argv)}\nSTDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise DemoError(f"Subprocess did not emit JSON: {' '.join(argv)}") from exc


def judge_case_once(case_paths: CasePaths) -> dict[str, Any]:
    verdict = run_subprocess_json(
        [sys.executable, str(REPO_ROOT / "scripts" / "slow_query_demo_verify.py"), str(case_paths.case_dir)]
    )
    judgement = run_subprocess_json(
        [sys.executable, str(REPO_ROOT / "scripts" / "slow_query_demo_judge.py"), str(case_paths.case_dir)]
    )
    return {
        "case_id": case_paths.case_dir.name,
        "verifier": verdict,
        "judge": judgement,
    }


def record_decision(
    campaign_paths: CampaignPaths,
    *,
    case_id: str,
    decision: str,
    reason: str,
) -> dict[str, Any]:
    if decision not in {"accept", "reject"}:
        raise DemoError("decision must be 'accept' or 'reject'")
    record = {
        "timestamp": utc_now(),
        "campaign_id": load_campaign_manifest(campaign_paths)["campaign_id"],
        "case_id": case_id,
        "decision": decision,
        "reason": reason,
    }
    target = (
        campaign_paths.accepted_cases_jsonl
        if decision == "accept"
        else campaign_paths.rejected_cases_jsonl
    )
    write_jsonl_record(target, record)
    write_jsonl_record(campaign_paths.research_log_jsonl, record)
    return record


def record_judgement(
    campaign_paths: CampaignPaths,
    *,
    case_id: str,
    judgement: dict[str, Any],
) -> dict[str, Any]:
    record = {
        "timestamp": utc_now(),
        "campaign_id": load_campaign_manifest(campaign_paths)["campaign_id"],
        "case_id": case_id,
        "relevance": judgement.get("relevance"),
        "diagnosis_pass": judgement.get("diagnosis_pass"),
        "repair_pass": judgement.get("repair_pass"),
    }
    write_jsonl_record(campaign_paths.judged_cases_jsonl, record)
    write_jsonl_record(campaign_paths.research_log_jsonl, {**record, "action": "judge_once"})
    return record


def cycle_once(
    campaign_paths: CampaignPaths,
    *,
    case_id: str | None = None,
) -> dict[str, Any]:
    run_result = run_case_once(campaign_paths, case_id=case_id)
    case_paths = CasePaths(Path(run_result["case_dir"]))
    if not case_paths.diagnosis_json.exists():
        return {
            **run_result,
            "status": "waiting_for_diagnosis",
            "next_step": "Write diagnoser outputs into workspace/current_candidate/diagnoser before running cycle-once again, or run judge-once after a separate diagnoser step.",
        }

    judgement_bundle = judge_case_once(case_paths)
    record_judgement(
        campaign_paths,
        case_id=case_paths.case_dir.name,
        judgement=judgement_bundle["judge"],
    )
    return {
        **run_result,
        "status": "judged",
        "verifier": judgement_bundle["verifier"],
        "judge": judgement_bundle["judge"],
    }


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Run the minimal autoresearch-style loop for slow-query campaigns."
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    init_parser = subparsers.add_parser("init-campaign", help="Create a new campaign.")
    init_parser.add_argument("campaign_id")
    init_parser.add_argument("--baseline", required=True, dest="baseline_id")
    init_parser.add_argument("--engine", default="postgresql")

    research_parser = subparsers.add_parser(
        "refresh-research-input",
        help="Build workspace/research_input.json from campaign program, baseline, and memory.",
    )
    research_parser.add_argument("campaign")

    promote_parser = subparsers.add_parser(
        "promote-candidate-mutations",
        help="Convert current candidate_mutations.json into proposal/scenario files.",
    )
    promote_parser.add_argument("campaign")

    generate_parser = subparsers.add_parser(
        "generate-candidate",
        help="Select the next repository-local template and write it into workspace/current_candidate/.",
    )
    generate_parser.add_argument("campaign")
    generate_parser.add_argument("--provider", choices=["claude", "codex"])

    research_view_parser = subparsers.add_parser(
        "materialize-research-view",
        help="Build an isolated filesystem bundle for the campaign research agent.",
    )
    research_view_parser.add_argument("campaign")
    research_view_parser.add_argument("output")

    stage_parser = subparsers.add_parser(
        "stage-current-candidate",
        help="Copy the current workspace candidate into a new case directory.",
    )
    stage_parser.add_argument("campaign")
    stage_parser.add_argument("--case-id")

    run_parser = subparsers.add_parser(
        "run-once",
        help="Stage the current candidate, materialize it into a case, and build isolated role views.",
    )
    run_parser.add_argument("campaign")
    run_parser.add_argument("--case-id")

    judge_parser = subparsers.add_parser(
        "judge-once",
        help="Run verify and judge for an already materialized case and store the judgement in campaign memory.",
    )
    judge_parser.add_argument("campaign")
    judge_parser.add_argument("case_id")

    diagnose_parser = subparsers.add_parser(
        "diagnose-case",
        help="Run the CLI diagnoser over a materialized case.",
    )
    diagnose_parser.add_argument("case")
    diagnose_parser.add_argument("--provider", choices=["claude", "codex"])

    score_parser = subparsers.add_parser(
        "score-case",
        help="Compute diagnosis-accuracy, user-impact, and value scores for a case.",
    )
    score_parser.add_argument("campaign")
    score_parser.add_argument("case_id")

    cycle_parser = subparsers.add_parser(
        "cycle-once",
        help="Stage and run the current candidate, then verify/judge if diagnoser outputs are already present in workspace/current_candidate/diagnoser/.",
    )
    cycle_parser.add_argument("campaign")
    cycle_parser.add_argument("--case-id")

    decision_parser = subparsers.add_parser(
        "record-decision",
        help="Append an accept/reject decision to campaign memory.",
    )
    decision_parser.add_argument("campaign")
    decision_parser.add_argument("case_id")
    decision_parser.add_argument("--decision", required=True, choices=["accept", "reject"])
    decision_parser.add_argument("--reason", required=True)

    autoresearch_parser = subparsers.add_parser(
        "run-autoresearch",
        help="Run the full repository-local AutoResearch loop for multiple iterations.",
    )
    autoresearch_parser.add_argument("campaign")
    autoresearch_parser.add_argument("--iterations", type=int, default=1)
    autoresearch_parser.add_argument("--min-value-score", type=float, default=0.0)
    autoresearch_parser.add_argument("--provider", choices=["claude", "codex"])

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    try:
        if args.command == "init-campaign":
            paths = initialize_campaign(
                campaign_id=args.campaign_id,
                baseline_id=args.baseline_id,
                engine=args.engine,
            )
            print(json.dumps({"campaign_dir": str(paths.campaign_dir)}, indent=2))
            return 0
        if args.command == "refresh-research-input":
            campaign_paths = resolve_campaign_paths(args.campaign)
            payload = refresh_research_input(campaign_paths)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "promote-candidate-mutations":
            campaign_paths = resolve_campaign_paths(args.campaign)
            payload = promote_candidate_mutations(campaign_paths)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "generate-candidate":
            campaign_paths = resolve_campaign_paths(args.campaign)
            payload = generate_candidate_from_templates(campaign_paths, provider=args.provider)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "materialize-research-view":
            output_path = materialize_research_view(args.campaign, args.output)
            print(json.dumps({"output": str(output_path)}, indent=2))
            return 0
        if args.command == "stage-current-candidate":
            campaign_paths = resolve_campaign_paths(args.campaign)
            case_paths = stage_current_candidate(campaign_paths, case_id=args.case_id)
            print(json.dumps({"case_dir": str(case_paths.case_dir)}, indent=2))
            return 0
        if args.command == "run-once":
            campaign_paths = resolve_campaign_paths(args.campaign)
            summary = run_case_once(campaign_paths, case_id=args.case_id)
            print(json.dumps(summary, indent=2, sort_keys=True))
            return 0
        if args.command == "judge-once":
            campaign_paths = resolve_campaign_paths(args.campaign)
            case_paths = resolve_case_paths(str(REPO_ROOT / "cases" / args.case_id))
            payload = judge_case_once(case_paths)
            record_judgement(
                campaign_paths,
                case_id=args.case_id,
                judgement=payload["judge"],
            )
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "diagnose-case":
            case_paths = resolve_case_paths(args.case)
            payload = diagnose_case(case_paths, provider=args.provider)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "score-case":
            campaign_paths = resolve_campaign_paths(args.campaign)
            case_paths = resolve_case_paths(str(REPO_ROOT / "cases" / args.case_id))
            payload = score_case_value(campaign_paths, case_paths)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "cycle-once":
            campaign_paths = resolve_campaign_paths(args.campaign)
            payload = cycle_once(campaign_paths, case_id=args.case_id)
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
        if args.command == "record-decision":
            campaign_paths = resolve_campaign_paths(args.campaign)
            record = record_decision(
                campaign_paths,
                case_id=args.case_id,
                decision=args.decision,
                reason=args.reason,
            )
            print(json.dumps(record, indent=2, sort_keys=True))
            return 0
        if args.command == "run-autoresearch":
            campaign_paths = resolve_campaign_paths(args.campaign)
            payload = run_autoresearch_campaign(
                campaign_paths,
                iterations=args.iterations,
                min_value_score=args.min_value_score,
                provider=args.provider,
            )
            print(json.dumps(payload, indent=2, sort_keys=True))
            return 0
    except DemoError as exc:
        print(f"ERROR: {exc}")
        return 1

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
