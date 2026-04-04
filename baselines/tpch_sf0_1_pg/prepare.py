#!/usr/bin/env python3
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile


BASELINE_DIR = Path(__file__).resolve().parent
CACHE_DIR = BASELINE_DIR / ".cache"
TOOL_DIR = CACHE_DIR / "tpch-dbgen"
RAW_DATA_DIR = CACHE_DIR / "sf0_1_raw"
CLEAN_DATA_DIR = CACHE_DIR / "sf0_1_clean"
DBGEN_REPO = "https://github.com/electrum/tpch-dbgen.git"
SCALE_FACTOR = "0.1"
TABLES = [
    "region",
    "nation",
    "supplier",
    "customer",
    "part",
    "partsupp",
    "orders",
    "lineitem",
]


class PrepareError(RuntimeError):
    pass


def run(
    argv: list[str],
    *,
    cwd: Path | None = None,
    env: dict[str, str] | None = None,
) -> str:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    proc = subprocess.run(
        argv,
        cwd=cwd,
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
    return run(
        ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-f", str(path)],
    )


def psql_command(database: str, command: str) -> str:
    return run(
        ["psql", "-X", "-v", "ON_ERROR_STOP=1", "-d", database, "-c", command],
    )


def ensure_tool_repo() -> None:
    if TOOL_DIR.exists():
        return
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    run(["git", "clone", "--depth", "1", DBGEN_REPO, str(TOOL_DIR)])


def ensure_tool_built() -> None:
    dbgen = TOOL_DIR / "dbgen"
    qgen = TOOL_DIR / "qgen"
    if dbgen.exists() and qgen.exists():
        return
    run(
        [
            "make",
            "DATABASE=ORACLE",
            "MACHINE=LINUX",
            "WORKLOAD=TPCH",
            "CC=gcc",
        ],
        cwd=TOOL_DIR,
    )


def ensure_raw_data() -> None:
    expected = [RAW_DATA_DIR / f"{table}.tbl" for table in TABLES]
    if all(path.exists() for path in expected):
        return
    if RAW_DATA_DIR.exists():
        shutil.rmtree(RAW_DATA_DIR)
    RAW_DATA_DIR.mkdir(parents=True, exist_ok=True)
    shutil.copy2(TOOL_DIR / "dists.dss", RAW_DATA_DIR / "dists.dss")
    run([str(TOOL_DIR / "dbgen"), "-f", "-s", SCALE_FACTOR], cwd=RAW_DATA_DIR)


def ensure_clean_data() -> None:
    expected = [CLEAN_DATA_DIR / f"{table}.tbl" for table in TABLES]
    if all(path.exists() for path in expected):
        return
    if CLEAN_DATA_DIR.exists():
        shutil.rmtree(CLEAN_DATA_DIR)
    CLEAN_DATA_DIR.mkdir(parents=True, exist_ok=True)
    for table in TABLES:
        raw_path = RAW_DATA_DIR / f"{table}.tbl"
        clean_path = CLEAN_DATA_DIR / f"{table}.tbl"
        with raw_path.open("r", encoding="utf-8") as src, clean_path.open(
            "w", encoding="utf-8"
        ) as dst:
            for line in src:
                dst.write(line.rstrip("\n").removesuffix("|") + "\n")


def build_copy_script() -> str:
    statements: list[str] = []
    for table in TABLES:
        data_path = CLEAN_DATA_DIR / f"{table}.tbl"
        statements.append(
            "\\copy "
            f"{table} "
            f"from '{data_path}' "
            "with (format csv, delimiter '|');"
        )
    return "\n".join(statements) + "\n"


def load_data(database: str) -> None:
    with tempfile.NamedTemporaryFile("w", suffix=".sql", delete=False) as handle:
        temp_path = Path(handle.name)
        handle.write(build_copy_script())
    try:
        psql_file(database, temp_path)
    finally:
        temp_path.unlink(missing_ok=True)


def main() -> int:
    database = os.environ.get("DEMO_DATABASE") or os.environ.get("PGDATABASE")
    if not database:
        raise PrepareError("DEMO_DATABASE or PGDATABASE must be set for baseline prepare")

    ensure_tool_repo()
    ensure_tool_built()
    ensure_raw_data()
    ensure_clean_data()

    psql_file(database, BASELINE_DIR / "sql" / "schema.sql")
    load_data(database)
    psql_file(database, BASELINE_DIR / "sql" / "indexes.sql")
    psql_command(database, "ANALYZE;")
    print(
        f"Prepared TPC-H baseline at scale factor {SCALE_FACTOR} into database {database}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
