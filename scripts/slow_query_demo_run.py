#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from time import perf_counter
from typing import Any


ROOT = Path(__file__).resolve().parent.parent


class DemoError(RuntimeError):
    pass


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


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def read_json(path: Path) -> Any:
    if not path.exists():
        raise DemoError(f"Required JSON file is missing: {path}")
    try:
        return json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        raise DemoError(f"Invalid JSON in {path}: {exc}") from exc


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
    step = 1
    if paths.events_jsonl.exists():
        with paths.events_jsonl.open("r", encoding="utf-8") as handle:
            step = sum(1 for _ in handle) + 1
    event: dict[str, Any] = {
        "step": step,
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


def resolve_case_paths(case_arg: str) -> CasePaths:
    case_dir = Path(case_arg)
    if not case_dir.is_absolute():
        case_dir = ROOT / case_dir
    case_dir = case_dir.resolve()
    if not case_dir.exists():
        raise DemoError(f"Case directory does not exist: {case_dir}")
    return CasePaths(case_dir=case_dir)


def ensure_case_dirs(paths: CasePaths) -> None:
    for directory in (
        paths.generator_dir,
        paths.scenario_dir,
        paths.generator_references_dir,
        paths.public_dir,
        paths.hidden_dir,
        paths.diagnoser_dir,
        paths.verifier_dir,
    ):
        directory.mkdir(parents=True, exist_ok=True)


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


def merged_env(extra: dict[str, str] | None = None) -> dict[str, str]:
    env = os.environ.copy()
    if extra:
        env.update(extra)
    return env


def run_cli(
    argv: list[str],
    *,
    env: dict[str, str] | None = None,
    cwd: Path | None = None,
    input_text: str | None = None,
) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        cwd=cwd,
        env=merged_env(env),
        input=input_text,
        text=True,
        capture_output=True,
        check=False,
    )


def require_success(
    proc: subprocess.CompletedProcess[str],
    *,
    action: str,
) -> str:
    if proc.returncode != 0:
        raise DemoError(
            f"{action} failed with exit code {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc.stdout


def check_postgres_available(env: dict[str, str] | None) -> None:
    proc = run_cli(["pg_isready"], env=env)
    if proc.returncode != 0:
        raise DemoError(
            "PostgreSQL is not available for the demo run.\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )


def dropdb(database: str, env: dict[str, str] | None) -> None:
    proc = run_cli(["dropdb", "--if-exists", database], env=env)
    require_success(proc, action=f"dropdb {database}")


def createdb(database: str, env: dict[str, str] | None) -> None:
    proc = run_cli(["createdb", database], env=env)
    require_success(proc, action=f"createdb {database}")


def psql_file(database: str, path: Path, env: dict[str, str] | None) -> str:
    proc = run_cli(
        ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-f", str(path)],
        env=env,
    )
    return require_success(proc, action=f"psql -f {path.name}")


def psql_command(database: str, sql: str, env: dict[str, str] | None) -> str:
    proc = run_cli(
        ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", sql],
        env=env,
    )
    return require_success(proc, action="psql -c")


def run_python_script(path: Path, env: dict[str, str] | None) -> str:
    proc = run_cli([sys.executable, str(path)], env=env, cwd=path.parent)
    return require_success(proc, action=f"python {path.name}")


def normalize_single_statement_sql(sql_text: str) -> str:
    stripped = sql_text.strip()
    stripped = re.sub(r";\s*$", "", stripped, flags=re.DOTALL)
    return stripped


def explain_sql(query_sql: str) -> str:
    return f"EXPLAIN (VERBOSE)\n{normalize_single_statement_sql(query_sql)};\n"


def explain_analyze_sql(query_sql: str) -> str:
    return f"EXPLAIN (ANALYZE, BUFFERS, VERBOSE)\n{normalize_single_statement_sql(query_sql)};\n"


def execute_query_once(
    database: str,
    query_sql: str,
    env: dict[str, str] | None,
) -> None:
    sql_text = f"{normalize_single_statement_sql(query_sql)};\n"
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        temp_path = Path(handle.name)
        handle.write(sql_text)
    try:
        proc = run_cli(
            ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-f", str(temp_path)],
            env=env,
        )
        require_success(proc, action="psql query warmup")
    finally:
        temp_path.unlink(missing_ok=True)


def execute_explain(
    database: str,
    query_sql: str,
    env: dict[str, str] | None,
    *,
    analyze: bool,
) -> tuple[str, float, float | None, float | None]:
    sql_text = explain_analyze_sql(query_sql) if analyze else explain_sql(query_sql)
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        temp_path = Path(handle.name)
        handle.write(sql_text)
    start = perf_counter()
    try:
        proc = run_cli(
            ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-f", str(temp_path)],
            env=env,
        )
        stdout = require_success(
            proc,
            action="psql explain analyze" if analyze else "psql explain",
        )
    finally:
        temp_path.unlink(missing_ok=True)
    wall_time_ms = (perf_counter() - start) * 1000.0
    planning_time_ms = parse_duration(stdout, "Planning Time")
    execution_time_ms = parse_duration(stdout, "Execution Time")
    return stdout, wall_time_ms, planning_time_ms, execution_time_ms


def parse_duration(output: str, label: str) -> float | None:
    match = re.search(rf"{re.escape(label)}:\s+([0-9.]+)\s+ms", output)
    if match:
        return float(match.group(1))
    return None


def record_output(
    *,
    paths: CasePaths,
    section_name: str,
    explain_output: str,
    explain_analyze_output: str,
    label: str,
) -> None:
    paths.explain_txt.parent.mkdir(parents=True, exist_ok=True)
    if section_name == "baseline":
        explain_header = "=== BASELINE EXPLAIN ==="
        analyze_header = "=== BASELINE EXPLAIN ANALYZE ==="
        mode = "baseline"
    else:
        explain_header = "=== DEGRADED EXPLAIN ==="
        analyze_header = "=== DEGRADED EXPLAIN ANALYZE ==="
        mode = "degraded"

    existing_explain = paths.explain_txt.read_text() if paths.explain_txt.exists() else ""
    existing_analyze = (
        paths.explain_analyze_txt.read_text() if paths.explain_analyze_txt.exists() else ""
    )
    explain_block = f"{explain_header}\n{explain_output}\n"
    analyze_block = f"{analyze_header}\n{explain_analyze_output}\n"
    if existing_explain:
        explain_block = f"{existing_explain}\n{explain_block}"
    if existing_analyze:
        analyze_block = f"{existing_analyze}\n{analyze_block}"
    paths.explain_txt.write_text(explain_block)
    paths.explain_analyze_txt.write_text(analyze_block)
    append_event(
        paths,
        actor="runner",
        action="capture_evidence",
        summary=f"Captured {mode} evidence for {label}.",
        metadata={
            "mode": mode,
            "explain_sha256": sha256_text(explain_output),
            "explain_analyze_sha256": sha256_text(explain_analyze_output),
        },
    )


def collect_metrics(
    *,
    explain_wall_ms: float,
    explain_analyze_wall_ms: float,
    explain_analyze_planning_ms: float | None,
    explain_analyze_execution_ms: float | None,
    explain_output: str,
    explain_analyze_output: str,
) -> dict[str, Any]:
    return {
        "explain": {
            "wall_time_ms": round(explain_wall_ms, 3),
            "output_sha256": sha256_text(explain_output),
        },
        "explain_analyze": {
            "wall_time_ms": round(explain_analyze_wall_ms, 3),
            "planning_time_ms": None
            if explain_analyze_planning_ms is None
            else round(explain_analyze_planning_ms, 3),
            "execution_time_ms": None
            if explain_analyze_execution_ms is None
            else round(explain_analyze_execution_ms, 3),
            "output_sha256": sha256_text(explain_analyze_output),
        },
    }


def collect_truth(paths: CasePaths) -> dict[str, Any]:
    proposal_path = paths.proposal_json
    case_json = read_json(paths.case_json)
    proposal = read_json(proposal_path) if proposal_path.exists() else {}
    root_causes: list[str] = []
    for source in (
        proposal.get("intended_root_causes", []),
        proposal.get("root_causes", []),
        case_json.get("expected_root_causes", []),
        case_json.get("target_root_causes", []),
    ):
        for item in source:
            if item not in root_causes:
                root_causes.append(item)
    if not root_causes:
        raise DemoError(
            "Could not infer hidden truth. Add intended_root_causes to proposal.json "
            "or expected_root_causes to case.json."
        )
    return {
        "root_causes": root_causes,
        "sources": {
            "proposal": str(proposal_path.relative_to(paths.case_dir)) if proposal_path.exists() else None,
            "case": str(paths.case_json.relative_to(paths.case_dir)),
        },
    }


def make_database_name(case_id: str) -> str:
    slug = re.sub(r"[^a-z0-9_]+", "_", case_id.lower())
    digest = sha256_text(case_id)[:8]
    raw = f"slowq_{slug}_{digest}"
    return raw[:63].rstrip("_")


def resolve_baseline_paths(baseline_id: str) -> tuple[Path, dict[str, Any]]:
    baseline_dir = ROOT / "baselines" / baseline_id
    manifest_path = baseline_dir / "manifest.json"
    if not baseline_dir.exists():
        raise DemoError(f"Baseline directory does not exist: {baseline_dir}")
    if not manifest_path.exists():
        raise DemoError(f"Baseline manifest is missing: {manifest_path}")
    return baseline_dir, read_json(manifest_path)


def resolve_query_path(baseline_dir: Path, baseline_manifest: dict[str, Any], query_id: str) -> Path:
    queries = baseline_manifest.get("queries", {})
    if query_id not in queries:
        raise DemoError(f"Target query '{query_id}' is not declared in the baseline manifest.")
    relative_path = queries[query_id].get("path")
    if not relative_path:
        raise DemoError(f"Baseline query '{query_id}' is missing a path in manifest.json")
    path = baseline_dir / relative_path
    if not path.exists():
        raise DemoError(f"Baseline query file is missing: {path}")
    return path


def apply_env_to_case(
    env_values: dict[str, str],
    *,
    database_name: str,
    baseline_id: str,
    baseline_dir: Path,
    case_id: str,
    case_dir: Path,
    target_query_id: str,
) -> dict[str, str]:
    env = merged_env(env_values)
    env["PGDATABASE"] = database_name
    env["DEMO_DATABASE"] = database_name
    env["DEMO_BASELINE_ID"] = baseline_id
    env["DEMO_BASELINE_DIR"] = str(baseline_dir)
    env["DEMO_CASE_ID"] = case_id
    env["DEMO_TARGET_QUERY_ID"] = target_query_id
    env["DEMO_ROOT"] = str(ROOT)
    env["DEMO_CASE_DIR"] = str(case_dir)
    return env


def run_baseline_prepare_script(path: Path, env: dict[str, str] | None) -> str:
    proc = run_cli([sys.executable, str(path)], env=env, cwd=path.parent)
    return require_success(proc, action=f"python baseline prepare {path.name}")


def clear_artifact_directory(directory: Path) -> None:
    if not directory.exists():
        return
    for child in directory.iterdir():
        if child.name.startswith("."):
            continue
        if child.is_dir():
            shutil.rmtree(child)
        else:
            child.unlink()


def run_case(case_arg: str) -> int:
    paths = resolve_case_paths(case_arg)
    ensure_case_dirs(paths)
    clear_artifact_directory(paths.public_dir)
    clear_artifact_directory(paths.hidden_dir)

    case_manifest = read_json(paths.manifest_json)
    case_id = case_manifest.get("case_id") or paths.case_dir.name
    baseline_id = case_manifest.get("baseline_id")
    if not baseline_id:
        raise DemoError("case manifest is missing baseline_id")
    if case_manifest.get("engine", "postgresql") != "postgresql":
        raise DemoError("demo v0 only supports PostgreSQL")

    scenario_case = read_json(paths.case_json)
    scenario_baseline_id = scenario_case.get("baseline_id")
    if scenario_baseline_id and scenario_baseline_id != baseline_id:
        raise DemoError(
            f"case.json baseline_id ({scenario_baseline_id}) does not match manifest baseline_id ({baseline_id})"
        )
    target_query_id = scenario_case.get("target_query_id")
    if not target_query_id:
        raise DemoError("case.json is missing target_query_id")

    baseline_dir, baseline_manifest = resolve_baseline_paths(baseline_id)
    if baseline_manifest.get("engine", "postgresql") != "postgresql":
        raise DemoError("baseline manifest engine must be postgresql for demo v0")
    prepare_python_rel = baseline_manifest.get("prepare_python")
    init_sql_path: Path | None = None
    prepare_python_path: Path | None = None
    if prepare_python_rel:
        prepare_python_path = baseline_dir / str(prepare_python_rel)
        if not prepare_python_path.exists():
            raise DemoError(f"Baseline prepare script is missing: {prepare_python_path}")
    else:
        init_sql_rel = baseline_manifest.get("init_sql", "init.sql")
        init_sql_path = baseline_dir / str(init_sql_rel)
        if not init_sql_path.exists():
            raise DemoError(f"Baseline init SQL is missing: {init_sql_path}")

    baseline_query_reference_path = resolve_query_path(
        baseline_dir, baseline_manifest, target_query_id
    )
    baseline_query_sql = baseline_query_reference_path.read_text()
    target_query_path = paths.workload_sql
    if not target_query_path.exists():
        raise DemoError(f"workload SQL is missing: {target_query_path}")
    target_query_sql = target_query_path.read_text()

    config_env = load_env_file(paths.config_env)
    baseline_env = apply_env_to_case(
        {},
        database_name=make_database_name(case_id),
        baseline_id=baseline_id,
        baseline_dir=baseline_dir,
        case_id=case_id,
        case_dir=paths.case_dir,
        target_query_id=target_query_id,
    )
    case_env = apply_env_to_case(
        config_env,
        database_name=baseline_env["PGDATABASE"],
        baseline_id=baseline_id,
        baseline_dir=baseline_dir,
        case_id=case_id,
        case_dir=paths.case_dir,
        target_query_id=target_query_id,
    )

    admin_env = dict(case_env)
    admin_env.pop("PGDATABASE", None)

    check_postgres_available(admin_env)

    append_event(
        paths,
        actor="runner",
        action="start",
        summary=f"Starting run for {case_id} on baseline {baseline_id}.",
        metadata={
            "case_id": case_id,
            "baseline_id": baseline_id,
            "target_query_id": target_query_id,
        },
    )

    dropdb(case_env["PGDATABASE"], admin_env)
    createdb(case_env["PGDATABASE"], admin_env)
    append_event(
        paths,
        actor="runner",
        action="reset_database",
        summary=f"Recreated database {case_env['PGDATABASE']}.",
    )

    if prepare_python_path is not None:
        baseline_prepare_output = run_baseline_prepare_script(
            prepare_python_path, baseline_env
        )
        append_event(
            paths,
            actor="runner",
            action="apply_baseline",
            summary=f"Applied baseline prepare script from {prepare_python_path.name}.",
            metadata={"output_sha256": sha256_text(baseline_prepare_output)},
        )
    else:
        assert init_sql_path is not None
        baseline_prepare_output = psql_file(
            baseline_env["PGDATABASE"], init_sql_path, baseline_env
        )
        append_event(
            paths,
            actor="runner",
            action="apply_baseline",
            summary=f"Applied baseline init SQL from {init_sql_path.name}.",
            metadata={"output_sha256": sha256_text(baseline_prepare_output)},
        )

    execute_query_once(baseline_env["PGDATABASE"], baseline_query_sql, baseline_env)
    append_event(
        paths,
        actor="runner",
        action="baseline_warmup",
        summary="Executed one warmup query run before baseline capture.",
    )

    baseline_explain_output, baseline_explain_wall_ms, _, _ = execute_explain(
        baseline_env["PGDATABASE"], baseline_query_sql, baseline_env, analyze=False
    )
    baseline_explain_analyze_output, baseline_explain_analyze_wall_ms, baseline_planning_ms, baseline_execution_ms = execute_explain(
        baseline_env["PGDATABASE"], baseline_query_sql, baseline_env, analyze=True
    )
    append_event(
        paths,
        actor="runner",
        action="baseline_capture",
        summary="Captured baseline explain and explain analyze outputs.",
        metadata={
            "explain_wall_time_ms": round(baseline_explain_wall_ms, 3),
            "analyze_wall_time_ms": round(baseline_explain_analyze_wall_ms, 3),
        },
    )

    applied_steps: list[dict[str, Any]] = []
    for label, filename in (
        ("config.env", paths.config_env),
        ("data.py", paths.data_py),
        ("data.sql", paths.data_sql),
        ("mutate.sql", paths.mutate_sql),
    ):
        if not filename.exists():
            continue
        if label == "config.env":
            applied_steps.append({"step": label, "file": str(filename.relative_to(paths.case_dir))})
            continue
        if label == "data.py":
            output = run_python_script(filename, case_env)
            applied_steps.append(
                {
                    "step": label,
                    "file": str(filename.relative_to(paths.case_dir)),
                    "output_sha256": sha256_text(output),
                }
            )
            append_event(
                paths,
                actor="runner",
                action="apply_data_py",
                summary=f"Executed {filename.name}.",
                metadata={"output_sha256": sha256_text(output)},
            )
            continue
        output = psql_file(case_env["PGDATABASE"], filename, case_env)
        applied_steps.append(
            {
                "step": label,
                "file": str(filename.relative_to(paths.case_dir)),
                "output_sha256": sha256_text(output),
            }
        )
        append_event(
            paths,
            actor="runner",
            action=f"apply_{label.replace('.', '_')}",
            summary=f"Applied {filename.name}.",
            metadata={"output_sha256": sha256_text(output)},
        )

    execute_query_once(case_env["PGDATABASE"], target_query_sql, case_env)
    append_event(
        paths,
        actor="runner",
        action="degraded_warmup",
        summary="Executed one warmup query run before degraded capture.",
    )

    degraded_explain_output, degraded_explain_wall_ms, _, _ = execute_explain(
        case_env["PGDATABASE"], target_query_sql, case_env, analyze=False
    )
    degraded_explain_analyze_output, degraded_explain_analyze_wall_ms, degraded_planning_ms, degraded_execution_ms = execute_explain(
        case_env["PGDATABASE"], target_query_sql, case_env, analyze=True
    )
    append_event(
        paths,
        actor="runner",
        action="degraded_capture",
        summary="Captured degraded explain and explain analyze outputs.",
        metadata={
            "explain_wall_time_ms": round(degraded_explain_wall_ms, 3),
            "analyze_wall_time_ms": round(degraded_explain_analyze_wall_ms, 3),
        },
    )

    combined_explain = "\n".join(
        [
            "=== BASELINE EXPLAIN ===",
            baseline_explain_output.rstrip(),
            "",
            "=== DEGRADED EXPLAIN ===",
            degraded_explain_output.rstrip(),
            "",
        ]
    )
    combined_analyze = "\n".join(
        [
            "=== BASELINE EXPLAIN ANALYZE ===",
            baseline_explain_analyze_output.rstrip(),
            "",
            "=== DEGRADED EXPLAIN ANALYZE ===",
            degraded_explain_analyze_output.rstrip(),
            "",
        ]
    )
    paths.explain_txt.write_text(combined_explain)
    paths.explain_analyze_txt.write_text(combined_analyze)

    metrics: dict[str, Any] = {
        "baseline": {
            "explain": {
                "wall_time_ms": round(baseline_explain_wall_ms, 3),
                "output_sha256": sha256_text(baseline_explain_output),
            },
            "explain_analyze": {
                "wall_time_ms": round(baseline_explain_analyze_wall_ms, 3),
                "planning_time_ms": None
                if baseline_planning_ms is None
                else round(baseline_planning_ms, 3),
                "execution_time_ms": None
                if baseline_execution_ms is None
                else round(baseline_execution_ms, 3),
                "output_sha256": sha256_text(baseline_explain_analyze_output),
            },
        },
        "degraded": {
            "explain": {
                "wall_time_ms": round(degraded_explain_wall_ms, 3),
                "output_sha256": sha256_text(degraded_explain_output),
            },
            "explain_analyze": {
                "wall_time_ms": round(degraded_explain_analyze_wall_ms, 3),
                "planning_time_ms": None
                if degraded_planning_ms is None
                else round(degraded_planning_ms, 3),
                "execution_time_ms": None
                if degraded_execution_ms is None
                else round(degraded_execution_ms, 3),
                "output_sha256": sha256_text(degraded_explain_analyze_output),
            },
        },
    }
    write_json(paths.metrics_json, metrics)

    truth = collect_truth(paths)
    write_json(paths.truth_json, truth)

    evidence = {
        "case_id": case_id,
        "baseline_id": baseline_id,
        "engine": "postgresql",
        "database_name": case_env["PGDATABASE"],
        "target_query_id": target_query_id,
        "target_query_path": str(target_query_path.relative_to(paths.case_dir)),
        "baseline_query_reference_path": str(
            baseline_query_reference_path.relative_to(baseline_dir)
        ),
        "artifacts": {
            "explain": str(paths.explain_txt.relative_to(paths.case_dir)),
            "explain_analyze": str(paths.explain_analyze_txt.relative_to(paths.case_dir)),
            "metrics": str(paths.metrics_json.relative_to(paths.case_dir)),
        },
        "metrics": metrics,
        "truth_sources": truth["sources"],
    }
    write_json(paths.evidence_json, evidence)

    run_report = {
        "case_id": case_id,
        "baseline_id": baseline_id,
        "target_query_id": target_query_id,
        "source_database": case_env["PGDATABASE"],
        "database_name": case_env["PGDATABASE"],
        "baseline_init_sql": None
        if init_sql_path is None
        else str(init_sql_path.relative_to(baseline_dir)),
        "baseline_prepare_python": None
        if prepare_python_path is None
        else str(prepare_python_path.relative_to(baseline_dir)),
        "target_query_path": str(target_query_path.relative_to(paths.case_dir)),
        "baseline_query_reference_path": str(
            baseline_query_reference_path.relative_to(baseline_dir)
        ),
        "applied_steps": applied_steps,
        "evidence_paths": {
            "evidence": str(paths.evidence_json.relative_to(paths.case_dir)),
            "explain": str(paths.explain_txt.relative_to(paths.case_dir)),
            "explain_analyze": str(paths.explain_analyze_txt.relative_to(paths.case_dir)),
            "metrics": str(paths.metrics_json.relative_to(paths.case_dir)),
        },
        "truth_sources": truth["sources"],
        "status": "completed",
        "created_at": datetime.now(UTC).isoformat(),
    }
    write_json(paths.run_report_json, run_report)

    append_event(
        paths,
        actor="runner",
        action="complete",
        summary=f"Completed run for {case_id}.",
        metadata={
            "database_name": case_env["PGDATABASE"],
            "baseline_execution_time_ms": metrics["baseline"]["explain_analyze"][
                "execution_time_ms"
            ],
            "degraded_execution_time_ms": metrics["degraded"]["explain_analyze"][
                "execution_time_ms"
            ],
        },
    )

    print(
        json.dumps(
            {
                "case_id": case_id,
                "baseline_id": baseline_id,
                "database_name": case_env["PGDATABASE"],
                "target_query_id": target_query_id,
                "status": "completed",
            },
            indent=2,
            sort_keys=True,
        )
    )
    return 0


def parse_args(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the slow-query demo case.")
    parser.add_argument("case_dir", help="Path to the case directory, e.g. cases/case_0001")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(sys.argv[1:] if argv is None else argv)
    try:
        return run_case(args.case_dir)
    except DemoError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
