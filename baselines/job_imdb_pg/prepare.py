#!/usr/bin/env python3
from __future__ import annotations

import os
from pathlib import Path
import subprocess
import tempfile


BASELINE_DIR = Path(__file__).resolve().parent
SCHEMA_SQL = BASELINE_DIR / "schema.sql"
INDEX_SQL = BASELINE_DIR / "fkindexes.sql"
TABLES = [
    "aka_name",
    "aka_title",
    "cast_info",
    "char_name",
    "comp_cast_type",
    "company_name",
    "company_type",
    "complete_cast",
    "info_type",
    "keyword",
    "kind_type",
    "link_type",
    "movie_companies",
    "movie_info",
    "movie_info_idx",
    "movie_keyword",
    "movie_link",
    "name",
    "person_info",
    "role_type",
    "title",
]


class PrepareError(RuntimeError):
    pass


def run(argv: list[str], *, env: dict[str, str] | None = None) -> str:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        argv,
        env=merged_env,
        text=True,
        capture_output=True,
        check=False,
    )
    if proc.returncode != 0:
        raise PrepareError(
            f"Command failed: {' '.join(argv)}\n"
            f"STDOUT:\n{proc.stdout}\n"
            f"STDERR:\n{proc.stderr}"
        )
    return proc.stdout


def psql_file(database: str, path: Path) -> str:
    return run(["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-f", str(path)])


def psql_command(database: str, command: str) -> str:
    return run(["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", command])


def resolve_csv_dir() -> Path:
    raw = os.environ.get("JOB_IMDB_CSV_DIR")
    if not raw:
        raise PrepareError("JOB_IMDB_CSV_DIR must point to a directory with JOB CSV dumps")
    csv_dir = Path(raw).expanduser().resolve()
    if not csv_dir.exists():
        raise PrepareError(f"JOB_IMDB_CSV_DIR does not exist: {csv_dir}")
    if not csv_dir.is_dir():
        raise PrepareError(f"JOB_IMDB_CSV_DIR is not a directory: {csv_dir}")
    return csv_dir


def validate_csv_files(csv_dir: Path) -> None:
    missing = [table for table in TABLES if not (csv_dir / f"{table}.csv").exists()]
    if missing:
        raise PrepareError(
            "JOB_IMDB_CSV_DIR is missing required CSV files: " + ", ".join(missing)
        )


def build_copy_script(csv_dir: Path) -> str:
    statements: list[str] = []
    for table in TABLES:
        csv_path = csv_dir / f"{table}.csv"
        statements.append(
            f"\\copy {table} from '{csv_path}' with (format csv);"
        )
    return "\n".join(statements) + "\n"


def load_data(database: str, csv_dir: Path) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        temp_path = Path(handle.name)
        handle.write(build_copy_script(csv_dir))
    try:
        psql_file(database, temp_path)
    finally:
        temp_path.unlink(missing_ok=True)


def main() -> int:
    database = os.environ.get("DEMO_DATABASE") or os.environ.get("PGDATABASE")
    if not database:
        raise PrepareError("DEMO_DATABASE or PGDATABASE must be set for baseline prepare")

    csv_dir = resolve_csv_dir()
    validate_csv_files(csv_dir)

    psql_file(database, SCHEMA_SQL)
    load_data(database, csv_dir)
    psql_file(database, INDEX_SQL)
    psql_command(database, "ANALYZE;")
    print(f"Prepared JOB baseline into database {database} from {csv_dir}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
