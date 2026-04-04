#!/usr/bin/env python3
from __future__ import annotations

import argparse
import shutil
from pathlib import Path
import sys


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.slow_query_demo_common import (  # noqa: E402
    DemoError,
    copy_path,
    read_json,
    resolve_campaign_paths,
)


def clear_output_dir(output_dir: Path) -> None:
    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)


def materialize_research_view(campaign_arg: str, output_dir: str | Path) -> Path:
    campaign_paths = resolve_campaign_paths(campaign_arg)
    output_path = Path(output_dir)
    clear_output_dir(output_path)

    manifest = read_json(campaign_paths.manifest_json)
    if not isinstance(manifest, dict):
        raise DemoError(f"Campaign manifest must contain a JSON object: {campaign_paths.manifest_json}")
    baseline_id = manifest.get("baseline_id")
    if not isinstance(baseline_id, str) or not baseline_id:
        raise DemoError("Campaign manifest is missing baseline_id")

    copy_path(campaign_paths.manifest_json, output_path / "campaign" / "manifest.json")
    copy_path(campaign_paths.program_md, output_path / "campaign" / "program.md")
    if campaign_paths.research_input_json.exists():
        copy_path(
            campaign_paths.research_input_json,
            output_path / "campaign" / "workspace" / "research_input.json",
        )
    workspace_prompt = campaign_paths.workspace_dir / "research_prompt.md"
    if workspace_prompt.exists():
        copy_path(
            workspace_prompt,
            output_path / "campaign" / "workspace" / "research_prompt.md",
        )
    copy_path(ROOT / "knowledge" / "researcher", output_path / "knowledge" / "researcher")
    copy_path(ROOT / "knowledge" / "generator", output_path / "knowledge" / "generator")
    copy_path(ROOT / "baselines" / baseline_id, output_path / "baselines" / baseline_id)
    return output_path


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Materialize an isolated research-agent filesystem view for a slow-query campaign."
    )
    parser.add_argument("campaign", help="Path to the campaign directory")
    parser.add_argument("output", help="Directory where the research view will be written")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = materialize_research_view(args.campaign, args.output)
    except DemoError as exc:
        print(f"ERROR: {exc}")
        return 1
    print(result)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
