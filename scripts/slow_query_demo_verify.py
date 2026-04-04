#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
import argparse
from contextlib import suppress
from datetime import UTC, datetime
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import time
from typing import Any
import sys
import hashlib


SCRIPT_DIR = Path(__file__).resolve().parent
if str(SCRIPT_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPT_DIR))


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
    def explain_txt(self) -> Path:
        return self.public_dir / "explain.txt"

    @property
    def explain_analyze_txt(self) -> Path:
        return self.public_dir / "explain_analyze.txt"

    @property
    def metrics_json(self) -> Path:
        return self.public_dir / "metrics.json"

    @property
    def evidence_json(self) -> Path:
        return self.public_dir / "evidence.json"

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


def resolve_case_paths(case_arg: str) -> CasePaths:
    case_dir = Path(case_arg)
    if not case_dir.is_absolute():
        case_dir = ROOT / case_dir
    case_dir = case_dir.resolve()
    if not case_dir.exists():
        raise DemoError(f"Case directory does not exist: {case_dir}")
    return CasePaths(case_dir=case_dir)


def ensure_case_directories(paths: CasePaths) -> None:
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


def require_file(path: Path) -> Path:
    if not path.exists():
        raise DemoError(f"Required file is missing: {path}")
    return path


def sha256_text(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def sha256_bytes(value: bytes) -> str:
    return hashlib.sha256(value).hexdigest()


def run_cli(
    argv: list[str],
    *,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        argv,
        env=merged_env,
        text=True,
        capture_output=True,
        check=False,
    )


def normalize_label(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[\s\-]+", "_", value)
    value = re.sub(r"_+", "_", value)
    return value


def normalize_label_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [normalize_label(value)]
    if isinstance(value, list):
        result: list[str] = []
        for item in value:
            if item is None:
                continue
            if isinstance(item, str):
                result.append(normalize_label(item))
            else:
                result.append(normalize_label(str(item)))
        return result
    return [normalize_label(str(value))]


def first_present(mapping: dict[str, Any], keys: list[str]) -> Any:
    for key in keys:
        if key in mapping and mapping[key] is not None:
            return mapping[key]
    return None


def load_case_json(paths: CasePaths) -> dict[str, Any]:
    data = read_json(paths.case_json)
    if not isinstance(data, dict):
        raise DemoError(f"case.json must contain a JSON object: {paths.case_json}")
    return data


def load_run_report(paths: CasePaths) -> dict[str, Any]:
    data = read_json(paths.run_report_json)
    if not isinstance(data, dict):
        raise DemoError(f"run_report.json must contain a JSON object: {paths.run_report_json}")
    return data


def load_truth(paths: CasePaths) -> dict[str, Any]:
    data = read_json(paths.truth_json)
    if not isinstance(data, dict):
        raise DemoError(f"truth.json must contain a JSON object: {paths.truth_json}")
    return data


def load_diagnosis(paths: CasePaths) -> dict[str, Any]:
    data = read_json(paths.diagnosis_json)
    if not isinstance(data, dict):
        raise DemoError(
            f"diagnosis.json must contain a JSON object: {paths.diagnosis_json}"
        )
    return data


def extract_truth_root_causes(truth: dict[str, Any]) -> list[str]:
    candidates = [
        truth.get("co_primary_root_causes"),
        truth.get("root_causes"),
        truth.get("root_cause"),
        truth.get("target_root_causes"),
    ]
    for candidate in candidates:
        labels = normalize_label_list(candidate)
        if labels:
            return labels
    return []


def extract_predicted_root_causes(diagnosis: dict[str, Any]) -> list[str]:
    candidates = [
        diagnosis.get("root_causes"),
        diagnosis.get("predicted_root_causes"),
        diagnosis.get("root_cause"),
        diagnosis.get("predicted_root_cause"),
    ]
    for candidate in candidates:
        labels = normalize_label_list(candidate)
        if labels:
            return labels
    return []


def extract_fix_sql(paths: CasePaths) -> Path | None:
    if paths.fix_sql.exists():
        return paths.fix_sql
    return None


def extract_fix_query(paths: CasePaths) -> Path | None:
    if paths.fix_query_sql.exists():
        return paths.fix_query_sql
    return None


def resolve_workload_sql_path(paths: CasePaths, case_json: dict[str, Any]) -> Path:
    candidate = first_present(
        case_json,
        [
            "workload_sql",
            "entry_sql",
            "workload_query",
            "target_sql",
        ],
    )
    if isinstance(candidate, str):
        candidate_path = Path(candidate)
        if not candidate_path.is_absolute():
            candidate_path = paths.scenario_dir / candidate_path
        if candidate_path.exists():
            return candidate_path
    workload_path = paths.workload_sql
    if workload_path.exists():
        return workload_path
    raise DemoError(
        "No workload SQL file found. Expected case.json to point to a workload file "
        "or generator/scenario/workload.sql to exist."
    )


def resolve_source_database(
    *,
    run_report: dict[str, Any],
    case_json: dict[str, Any],
    explicit_source_db: str | None,
) -> str:
    if explicit_source_db:
        return explicit_source_db

    candidate = first_present(
        run_report,
        [
            "source_database",
            "database_name",
            "database",
            "materialized_database",
            "case_database",
        ],
    )
    if isinstance(candidate, str) and candidate.strip():
        return candidate.strip()

    candidate = first_present(
        case_json,
        [
            "materialized_database",
            "database_name",
            "database",
        ],
    )
    if isinstance(candidate, str) and candidate.strip():
        return candidate.strip()

    raise DemoError(
        "Could not determine the source database name. Provide it in "
        "hidden/run_report.json or pass --source-db."
    )


def build_verify_database_name(paths: CasePaths) -> str:
    stem = normalize_label(paths.case_dir.name)
    suffix = sha256_text(f"{paths.case_dir}:{os.getpid()}:{time.time_ns()}")[:10]
    return f"slow_query_verify_{stem}_{suffix}"


def query_env(base_env: dict[str, str], database: str) -> dict[str, str]:
    env = dict(base_env)
    env["PGDATABASE"] = database
    return env


def strip_semicolon(sql_text: str) -> str:
    text = sql_text.strip()
    while text.endswith(";"):
        text = text[:-1].rstrip()
    return text


def build_copy_sql(query_sql: str) -> str:
    body = strip_semicolon(query_sql)
    if not body:
        raise DemoError("Query SQL is empty")
    return f"COPY (\n{body}\n) TO STDOUT WITH CSV;"


def run_psql_file_raw(
    *,
    database: str,
    file_path: Path,
    env: dict[str, str],
) -> subprocess.CompletedProcess[bytes]:
    proc = subprocess.run(
        [
            "psql",
            "-X",
            "-q",
            "-v",
            "ON_ERROR_STOP=1",
            "-d",
            database,
            "-f",
            str(file_path),
        ],
        env=env,
        capture_output=True,
        check=False,
    )
    return proc


def run_sql_file(
    *,
    database: str,
    file_path: Path,
    env: dict[str, str],
    action: str,
) -> str:
    require_file(file_path)
    proc = run_cli(
        [
            "psql",
            "-X",
            "-q",
            "-v",
            "ON_ERROR_STOP=1",
            "-d",
            database,
            "-f",
            str(file_path),
        ],
        env=env,
    )
    if proc.returncode != 0:
        raise DemoError(
            f"{action} failed with exit code {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )
    return proc.stdout


def clone_database(*, source: str, target: str, env: dict[str, str]) -> None:
    proc = run_cli(["createdb", "-T", source, target], env=env)
    if proc.returncode != 0:
        raise DemoError(
            f"createdb -T {source} {target} failed with exit code {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )


def run_query_with_csv(
    *,
    database: str,
    sql_text: str,
    env: dict[str, str],
) -> tuple[bytes, float, str]:
    wrapped_sql = build_copy_sql(sql_text)
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        handle.write(wrapped_sql)
        temp_path = Path(handle.name)

    start = time.perf_counter()
    try:
        proc = run_psql_file_raw(database=database, file_path=temp_path, env=env)
    finally:
        with suppress(FileNotFoundError):
            temp_path.unlink()
    elapsed_ms = (time.perf_counter() - start) * 1000.0

    stdout_text = proc.stdout.decode("utf-8", errors="surrogateescape")
    stderr_text = proc.stderr.decode("utf-8", errors="surrogateescape")
    if proc.returncode != 0:
        raise DemoError(
            f"Query execution failed with exit code {proc.returncode}\n"
            f"STDOUT:\n{stdout_text}\nSTDERR:\n{stderr_text}"
        )
    return proc.stdout, elapsed_ms, stdout_text


def run_explain_analyze_timing(
    *,
    database: str,
    sql_text: str,
    env: dict[str, str],
) -> float:
    explain_sql = (
        "EXPLAIN (ANALYZE, FORMAT JSON)\n"
        f"{strip_semicolon(sql_text)};\n"
    )
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        handle.write(explain_sql)
        temp_path = Path(handle.name)

    try:
        proc = run_cli(
            [
                "psql",
                "-X",
                "-q",
                "-t",
                "-A",
                "-v",
                "ON_ERROR_STOP=1",
                "-d",
                database,
                "-f",
                str(temp_path),
            ],
            env=env,
        )
    finally:
        with suppress(FileNotFoundError):
            temp_path.unlink()

    if proc.returncode != 0:
        raise DemoError(
            f"EXPLAIN ANALYZE failed with exit code {proc.returncode}\n"
            f"STDOUT:\n{proc.stdout}\nSTDERR:\n{proc.stderr}"
        )

    try:
        payload = json.loads(proc.stdout)
        if not isinstance(payload, list) or not payload or not isinstance(payload[0], dict):
            raise ValueError("Unexpected EXPLAIN JSON structure")
        execution_time = payload[0].get("Execution Time")
        if not isinstance(execution_time, (int, float)):
            raise ValueError("Missing Execution Time in EXPLAIN JSON")
    except (json.JSONDecodeError, ValueError) as exc:
        raise DemoError(f"Could not parse EXPLAIN ANALYZE JSON output: {exc}") from exc

    return float(execution_time)


def read_sql_text(path: Path) -> str:
    require_file(path)
    return path.read_text()


def apply_environment(path: CasePaths, verify_database: str, base_env: dict[str, str]) -> dict[str, str]:
    env = dict(base_env)
    env.update(load_env_file(path.config_env))
    env["PGDATABASE"] = verify_database
    return env


def maybe_apply_fix(
    *,
    verify_database: str,
    env: dict[str, str],
    fix_sql: Path | None,
) -> str | None:
    if fix_sql is None:
        return None
    return run_sql_file(
        database=verify_database,
        file_path=fix_sql,
        env=env,
        action=f"apply repair file {fix_sql.name}",
    )


@dataclass
class VerificationResult:
    case_id: str
    source_database: str
    verify_database: str
    truth_root_causes: list[str]
    predicted_root_causes: list[str]
    root_cause_scored: bool
    semantic_equivalent: bool
    latency_improved: bool
    pre_latency_ms: float
    post_latency_ms: float
    speedup_ratio: float
    repair_pass: bool
    overall_pass: bool
    fix_applied: bool
    fix_query_used: bool
    pre_result_sha256: str
    post_result_sha256: str
    verification_error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "case_id": self.case_id,
            "source_database": self.source_database,
            "verify_database": self.verify_database,
            "truth_root_causes": self.truth_root_causes,
            "predicted_root_causes": self.predicted_root_causes,
            "root_cause_scored": self.root_cause_scored,
            "semantic_equivalent": self.semantic_equivalent,
            "latency_improved": self.latency_improved,
            "pre_latency_ms": round(self.pre_latency_ms, 3),
            "post_latency_ms": round(self.post_latency_ms, 3),
            "speedup_ratio": round(self.speedup_ratio, 6),
            "repair_pass": self.repair_pass,
            "overall_pass": self.overall_pass,
            "fix_applied": self.fix_applied,
            "fix_query_used": self.fix_query_used,
            "pre_result_sha256": self.pre_result_sha256,
            "post_result_sha256": self.post_result_sha256,
        }
        if self.verification_error is not None:
            payload["verification_error"] = self.verification_error
        return payload


def verify_case(paths: CasePaths, *, source_db_override: str | None, keep_db: bool) -> VerificationResult:
    ensure_case_directories(paths)

    case_json = load_case_json(paths)
    run_report = load_run_report(paths)
    truth = load_truth(paths)
    diagnosis = load_diagnosis(paths)

    case_id = str(
        first_present(
            case_json,
            ["case_id", "id"],
        )
        or paths.case_dir.name
    )
    source_database = resolve_source_database(
        run_report=run_report,
        case_json=case_json,
        explicit_source_db=source_db_override,
    )
    verify_database = build_verify_database_name(paths)
    base_env = os.environ.copy()
    env = apply_environment(paths, verify_database, base_env)
    admin_env = dict(env)
    admin_env.pop("PGDATABASE", None)

    truth_root_causes = extract_truth_root_causes(truth)
    predicted_root_causes = extract_predicted_root_causes(diagnosis)

    workload_sql_path = resolve_workload_sql_path(paths, case_json)
    workload_sql = strip_semicolon(read_sql_text(workload_sql_path))
    fix_sql = extract_fix_sql(paths)
    fix_query = extract_fix_query(paths)
    fix_query_used = fix_query is not None

    pre_latency_ms: float
    post_latency_ms: float
    fix_apply_summary: str | None = None

    verify_db_created = False
    try:
        clone_database(source=source_database, target=verify_database, env=admin_env)
        verify_db_created = True

        pre_result, _pre_wall_ms, _pre_result_text = run_query_with_csv(
            database=verify_database,
            sql_text=workload_sql,
            env=env,
        )
        pre_latency_ms = run_explain_analyze_timing(
            database=verify_database,
            sql_text=workload_sql,
            env=env,
        )

        if fix_sql is not None:
            fix_apply_summary = maybe_apply_fix(
                verify_database=verify_database,
                env=env,
                fix_sql=fix_sql,
            )

        post_query_path = fix_query or workload_sql_path
        post_query_sql = strip_semicolon(read_sql_text(post_query_path))
        result_post, _post_wall_ms, _post_result_text = run_query_with_csv(
            database=verify_database,
            sql_text=post_query_sql,
            env=env,
        )
        post_latency_ms = run_explain_analyze_timing(
            database=verify_database,
            sql_text=post_query_sql,
            env=env,
        )
    except DemoError as exc:
        verification_error = str(exc)
        result = VerificationResult(
            case_id=case_id,
            source_database=source_database,
            verify_database=verify_database,
            truth_root_causes=truth_root_causes,
            predicted_root_causes=predicted_root_causes,
            root_cause_scored=False,
            semantic_equivalent=False,
            latency_improved=False,
            pre_latency_ms=0.0,
            post_latency_ms=0.0,
            speedup_ratio=0.0,
            repair_pass=False,
            overall_pass=False,
            fix_applied=fix_sql is not None,
            fix_query_used=fix_query_used,
            pre_result_sha256="",
            post_result_sha256="",
            verification_error=verification_error,
        )
        write_json(paths.verdict_json, result.to_dict())
        append_event(
            paths,
            actor="verifier",
            action="verification_failed",
            summary=verification_error,
            target=case_id,
        )
        if verify_db_created and not keep_db:
            with suppress(Exception):
                run_cli(["dropdb", "--if-exists", verify_database], env=admin_env)
        raise

    semantic_equivalent = pre_result == result_post
    latency_improved = post_latency_ms < pre_latency_ms
    speedup_ratio = float("inf") if post_latency_ms == 0 else pre_latency_ms / post_latency_ms
    repair_pass = semantic_equivalent and latency_improved
    overall_pass = repair_pass

    result = VerificationResult(
        case_id=case_id,
        source_database=source_database,
        verify_database=verify_database,
        truth_root_causes=truth_root_causes,
        predicted_root_causes=predicted_root_causes,
        root_cause_scored=False,
        semantic_equivalent=semantic_equivalent,
        latency_improved=latency_improved,
        pre_latency_ms=pre_latency_ms,
        post_latency_ms=post_latency_ms,
        speedup_ratio=speedup_ratio,
        repair_pass=repair_pass,
        overall_pass=overall_pass,
        fix_applied=fix_sql is not None,
        fix_query_used=fix_query_used,
        pre_result_sha256=sha256_bytes(pre_result),
        post_result_sha256=sha256_bytes(result_post),
    )

    write_json(paths.verdict_json, result.to_dict())

    append_event(
        paths,
        actor="verifier",
        action="verification_complete",
        summary=(
            f"semantic_equivalent={semantic_equivalent}, "
            f"latency_improved={latency_improved}"
        ),
        target=case_id,
        metadata={
            "pre_latency_ms": round(pre_latency_ms, 3),
            "post_latency_ms": round(post_latency_ms, 3),
            "speedup_ratio": round(speedup_ratio, 6),
            "fix_applied": fix_sql is not None,
            "fix_query_used": fix_query_used,
            "fix_apply_summary": fix_apply_summary,
        },
    )

    if not keep_db:
        with suppress(Exception):
            run_cli(["dropdb", "--if-exists", verify_database], env=admin_env)

    return result


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Verify a slow-query demo case.")
    parser.add_argument("case_dir", help="Path to the case directory.")
    parser.add_argument(
        "--source-db",
        dest="source_db",
        help="Override the source database name used to clone the verify database.",
    )
    parser.add_argument(
        "--keep-db",
        action="store_true",
        help="Keep the temporary verify database after verification.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    paths = resolve_case_paths(args.case_dir)

    try:
        result = verify_case(paths, source_db_override=args.source_db, keep_db=args.keep_db)
    except DemoError as exc:
        print(f"VERIFY FAILED: {exc}")
        return 1

    verdict = result.to_dict()
    print(json.dumps(verdict, indent=2, sort_keys=True))
    return 0 if verdict["overall_pass"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
