#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
from typing import Any


ROOT = Path(__file__).resolve().parent.parent


class DemoError(RuntimeError):
    """Raised when the demo filesystem contract or CLI execution fails."""


@dataclass(frozen=True)
class CasePaths:
    case_dir: Path

    @property
    def manifest_json(self) -> Path:
        return self.case_dir / "manifest.json"

    @property
    def events_jsonl(self) -> Path:
        return self.case_dir / "events.jsonl"

    @property
    def generator_dir(self) -> Path:
        return self.case_dir / "generator"

    @property
    def scenario_dir(self) -> Path:
        return self.generator_dir / "scenario"

    @property
    def generator_references_dir(self) -> Path:
        return self.generator_dir / "references"

    @property
    def proposal_json(self) -> Path:
        return self.generator_dir / "proposal.json"

    @property
    def case_json(self) -> Path:
        return self.scenario_dir / "case.json"

    @property
    def config_env(self) -> Path:
        return self.scenario_dir / "config.env"

    @property
    def data_py(self) -> Path:
        return self.scenario_dir / "data.py"

    @property
    def data_sql(self) -> Path:
        return self.scenario_dir / "data.sql"

    @property
    def mutate_sql(self) -> Path:
        return self.scenario_dir / "mutate.sql"

    @property
    def workload_sql(self) -> Path:
        return self.scenario_dir / "workload.sql"

    @property
    def public_dir(self) -> Path:
        return self.case_dir / "public"

    @property
    def hidden_dir(self) -> Path:
        return self.case_dir / "hidden"

    @property
    def diagnoser_dir(self) -> Path:
        return self.case_dir / "diagnoser"

    @property
    def verifier_dir(self) -> Path:
        return self.case_dir / "verifier"

    @property
    def judge_dir(self) -> Path:
        return self.case_dir / "judge"

    @property
    def evidence_json(self) -> Path:
        return self.public_dir / "evidence.json"

    @property
    def explain_txt(self) -> Path:
        return self.public_dir / "explain.txt"

    @property
    def explain_analyze_txt(self) -> Path:
        return self.public_dir / "explain_analyze.txt"

    @property
    def metrics_json(self) -> Path:
        return self.public_dir / "metrics.json"

    @property
    def truth_json(self) -> Path:
        return self.hidden_dir / "truth.json"

    @property
    def run_report_json(self) -> Path:
        return self.hidden_dir / "run_report.json"

    @property
    def diagnosis_json(self) -> Path:
        return self.diagnoser_dir / "diagnosis.json"

    @property
    def fix_sql(self) -> Path:
        return self.diagnoser_dir / "fix.sql"

    @property
    def fix_query_sql(self) -> Path:
        return self.diagnoser_dir / "fix_query.sql"

    @property
    def verdict_json(self) -> Path:
        return self.verifier_dir / "verdict.json"

    @property
    def judgement_json(self) -> Path:
        return self.judge_dir / "judgement.json"


@dataclass(frozen=True)
class CandidatePaths:
    candidate_dir: Path

    @property
    def proposal_json(self) -> Path:
        return self.candidate_dir / "proposal.json"

    @property
    def candidate_mutations_json(self) -> Path:
        return self.candidate_dir / "candidate_mutations.json"

    @property
    def research_notes_md(self) -> Path:
        return self.candidate_dir / "research_notes.md"

    @property
    def notes_md(self) -> Path:
        return self.candidate_dir / "notes.md"

    @property
    def references_dir(self) -> Path:
        return self.candidate_dir / "references"

    @property
    def scenario_dir(self) -> Path:
        return self.candidate_dir / "scenario"

    @property
    def diagnoser_dir(self) -> Path:
        return self.candidate_dir / "diagnoser"

    @property
    def diagnosis_json(self) -> Path:
        return self.diagnoser_dir / "diagnosis.json"

    @property
    def fix_sql(self) -> Path:
        return self.diagnoser_dir / "fix.sql"

    @property
    def fix_query_sql(self) -> Path:
        return self.diagnoser_dir / "fix_query.sql"


@dataclass(frozen=True)
class CampaignPaths:
    campaign_dir: Path

    @property
    def manifest_json(self) -> Path:
        return self.campaign_dir / "manifest.json"

    @property
    def program_md(self) -> Path:
        return self.campaign_dir / "program.md"

    @property
    def workspace_dir(self) -> Path:
        return self.campaign_dir / "workspace"

    @property
    def current_candidate_dir(self) -> Path:
        return self.workspace_dir / "current_candidate"

    @property
    def current_candidate(self) -> CandidatePaths:
        return CandidatePaths(self.current_candidate_dir)

    @property
    def research_input_json(self) -> Path:
        return self.workspace_dir / "research_input.json"

    @property
    def role_views_dir(self) -> Path:
        return self.workspace_dir / "role_views"

    @property
    def memory_dir(self) -> Path:
        return self.campaign_dir / "memory"

    @property
    def research_log_jsonl(self) -> Path:
        return self.memory_dir / "research_log.jsonl"

    @property
    def accepted_cases_jsonl(self) -> Path:
        return self.memory_dir / "accepted_cases.jsonl"

    @property
    def rejected_cases_jsonl(self) -> Path:
        return self.memory_dir / "rejected_cases.jsonl"

    @property
    def judged_cases_jsonl(self) -> Path:
        return self.memory_dir / "judged_cases.jsonl"

    @property
    def scored_cases_jsonl(self) -> Path:
        return self.memory_dir / "scored_cases.jsonl"

    @property
    def autoresearch_runs_jsonl(self) -> Path:
        return self.memory_dir / "autoresearch_runs.jsonl"


def ensure_case_directories(paths: CasePaths) -> None:
    for directory in (
        paths.generator_dir,
        paths.scenario_dir,
        paths.generator_references_dir,
        paths.public_dir,
        paths.hidden_dir,
        paths.diagnoser_dir,
        paths.verifier_dir,
        paths.judge_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def ensure_campaign_directories(paths: CampaignPaths) -> None:
    for directory in (
        paths.campaign_dir,
        paths.workspace_dir,
        paths.current_candidate_dir,
        paths.current_candidate.references_dir,
        paths.current_candidate.scenario_dir,
        paths.current_candidate.diagnoser_dir,
        paths.role_views_dir,
        paths.memory_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)


def resolve_case_paths(case_arg: str) -> CasePaths:
    case_dir = Path(case_arg)
    if not case_dir.is_absolute():
        case_dir = ROOT / case_dir
    case_dir = case_dir.resolve()
    if not case_dir.exists():
        raise DemoError(f"Case directory does not exist: {case_dir}")
    return CasePaths(case_dir=case_dir)


def resolve_campaign_paths(campaign_arg: str) -> CampaignPaths:
    campaign_dir = Path(campaign_arg)
    if not campaign_dir.is_absolute():
        candidate_root = ROOT / "campaigns" / campaign_arg
        campaign_dir = candidate_root if candidate_root.exists() else ROOT / campaign_arg
    campaign_dir = campaign_dir.resolve()
    if not campaign_dir.exists():
        raise DemoError(f"Campaign directory does not exist: {campaign_dir}")
    return CampaignPaths(campaign_dir=campaign_dir)


def read_json(path: Path) -> Any:
    if not path.exists():
        raise DemoError(f"Required JSON file is missing: {path}")
    return json.loads(path.read_text())


def write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n")


def append_event(
    paths: CasePaths,
    *,
    actor: str,
    action: str,
    summary: str,
    target: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> None:
    existing_steps = 0
    if paths.events_jsonl.exists():
        with paths.events_jsonl.open("r", encoding="utf-8") as handle:
            existing_steps = sum(1 for _ in handle)
    event: dict[str, Any] = {
        "step": existing_steps + 1,
        "timestamp": datetime.now(UTC).isoformat(),
        "actor": actor,
        "action": action,
        "summary": summary,
    }
    if target is not None:
        event["target"] = target
    if metadata:
        event["metadata"] = metadata
    paths.events_jsonl.parent.mkdir(parents=True, exist_ok=True)
    with paths.events_jsonl.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(event, sort_keys=True) + "\n")


def load_env_file(path: Path) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text().splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise DemoError(f"Invalid config.env line: {raw_line}")
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip()
    return values


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def run_cli(
    argv: list[str],
    *,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        argv,
        cwd=cwd,
        env=merged_env,
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def write_jsonl_record(path: Path, payload: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(payload, sort_keys=True) + "\n")


def next_case_id(cases_root: Path | None = None) -> str:
    root = cases_root or (ROOT / "cases")
    highest = 0
    if root.exists():
        for path in root.iterdir():
            if not path.is_dir():
                continue
            name = path.name
            if not name.startswith("case_"):
                continue
            suffix = name.removeprefix("case_")
            if suffix.isdigit():
                highest = max(highest, int(suffix))
    return f"case_{highest + 1:04d}"


def copy_path(source: Path, destination: Path) -> None:
    if not source.exists():
        raise DemoError(f"Source path does not exist: {source}")
    if source.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        return
    shutil.copytree(source, destination, dirs_exist_ok=True)
