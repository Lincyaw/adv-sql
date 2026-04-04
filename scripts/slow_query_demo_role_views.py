#!/usr/bin/env python3
from __future__ import annotations

from dataclasses import dataclass
import argparse
import shutil
from pathlib import Path
import sys


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.slow_query_demo_common import CasePaths, DemoError, read_json  # noqa: E402
from scripts.slow_query_demo_common import resolve_case_paths  # noqa: E402


@dataclass(frozen=True)
class RoleViewSpec:
    name: str
    paths: tuple[Path, ...]


ROLE_SPECS = {
    "generator": RoleViewSpec(
        name="generator",
        paths=(
            Path("knowledge/generator"),
        ),
    ),
    "diagnoser": RoleViewSpec(
        name="diagnoser",
        paths=(
            Path("knowledge/diagnoser"),
        ),
    ),
    "verifier": RoleViewSpec(
        name="verifier",
        paths=(
            Path("knowledge/verifier"),
        ),
    ),
    "judge": RoleViewSpec(
        name="judge",
        paths=(
            Path("knowledge/judge"),
        ),
    ),
}


def read_case_paths(case_dir: Path) -> CasePaths:
    return CasePaths(case_dir=case_dir)


def load_case_id(paths: CasePaths) -> str:
    manifest = read_json(paths.manifest_json)
    if not isinstance(manifest, dict):
        raise DemoError(f"manifest.json must contain a JSON object: {paths.manifest_json}")
    case_id = manifest.get("case_id")
    if isinstance(case_id, str) and case_id:
        return case_id
    return paths.case_dir.name


def clear_output_dir(output_dir: Path) -> None:
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)


def copy_tree(source: Path, destination: Path) -> None:
    if not source.exists():
        raise DemoError(f"Source path is missing: {source}")
    if source.is_file():
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        return
    shutil.copytree(
        source,
        destination,
        dirs_exist_ok=True,
        ignore=shutil.ignore_patterns(".*", "__pycache__", "*.pyc", "*.pyo"),
    )


def copy_case_file(
    paths: CasePaths, relpath: Path, destination_root: Path, case_id: str
) -> None:
    copy_tree(paths.case_dir / relpath, destination_root / "cases" / case_id / relpath)


def copy_baseline_tree(baseline_id: str, destination_root: Path) -> None:
    baseline_dir = ROOT / "baselines" / baseline_id
    copy_tree(baseline_dir, destination_root / "baselines" / baseline_id)


def load_baseline_id(paths: CasePaths) -> str:
    manifest = read_json(paths.manifest_json)
    if not isinstance(manifest, dict):
        raise DemoError(f"manifest.json must contain a JSON object: {paths.manifest_json}")
    baseline_id = manifest.get("baseline_id")
    if not isinstance(baseline_id, str) or not baseline_id:
        raise DemoError("manifest.json is missing baseline_id")
    return baseline_id


def materialize_generator_view(paths: CasePaths, destination_root: Path) -> None:
    case_id = load_case_id(paths)
    baseline_id = load_baseline_id(paths)
    for relpath in (
        Path("manifest.json"),
        Path("generator"),
    ):
        copy_case_file(paths, relpath, destination_root, case_id)
    copy_baseline_tree(baseline_id, destination_root)
    for relpath in ROLE_SPECS["generator"].paths:
        copy_tree(ROOT / relpath, destination_root / relpath)


def materialize_diagnoser_view(paths: CasePaths, destination_root: Path) -> None:
    case_id = load_case_id(paths)
    for relpath in (
        Path("manifest.json"),
        Path("public"),
    ):
        copy_case_file(paths, relpath, destination_root, case_id)
    for relpath in ROLE_SPECS["diagnoser"].paths:
        copy_tree(ROOT / relpath, destination_root / relpath)


def materialize_verifier_view(paths: CasePaths, destination_root: Path) -> None:
    case_id = load_case_id(paths)
    for relpath in (
        Path("manifest.json"),
        Path("public"),
        Path("hidden"),
        Path("diagnoser"),
    ):
        copy_case_file(paths, relpath, destination_root, case_id)
    for relpath in ROLE_SPECS["verifier"].paths:
        copy_tree(ROOT / relpath, destination_root / relpath)


def materialize_judge_view(paths: CasePaths, destination_root: Path) -> None:
    case_id = load_case_id(paths)
    for relpath in (
        Path("manifest.json"),
        Path("public"),
        Path("hidden"),
        Path("diagnoser"),
    ):
        copy_case_file(paths, relpath, destination_root, case_id)
    for relpath in ROLE_SPECS["judge"].paths:
        copy_tree(ROOT / relpath, destination_root / relpath)


def materialize_role_views(case_arg: str, output_dir: str | Path) -> dict[str, Path]:
    paths = read_case_paths(resolve_case_paths(case_arg).case_dir)
    output_path = Path(output_dir)
    clear_output_dir(output_path)

    role_roots = {
        "generator": output_path / "generator",
        "diagnoser": output_path / "diagnoser",
        "verifier": output_path / "verifier",
        "judge": output_path / "judge",
    }

    materialize_generator_view(paths, role_roots["generator"])
    materialize_diagnoser_view(paths, role_roots["diagnoser"])
    materialize_verifier_view(paths, role_roots["verifier"])
    materialize_judge_view(paths, role_roots["judge"])
    return role_roots


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Materialize role-specific filesystem views for a slow-query demo case."
    )
    parser.add_argument("case", help="Path to the case directory")
    parser.add_argument("output", help="Directory where role bundles will be written")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    materialize_role_views(args.case, args.output)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
