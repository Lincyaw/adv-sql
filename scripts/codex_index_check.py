#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path

import yaml  # type: ignore[import-untyped]


ROOT = Path(__file__).resolve().parent.parent
CLAUDE_DIR = ROOT / ".claude"
INDEX_PATH = CLAUDE_DIR / "index.yaml"


def check_file(path_str: str) -> str | None:
    path = CLAUDE_DIR / path_str
    if not path.exists():
        return f"Missing referenced file: {path_str}"
    return None


def main() -> int:
    if not INDEX_PATH.exists():
        print("ERROR: .claude/index.yaml is missing")
        return 1

    data = yaml.safe_load(INDEX_PATH.read_text()) or {}
    concepts = data.get("concepts", {})
    errors: list[str] = []

    for concept_name, concept_data in concepts.items():
        design = concept_data.get("design")
        if design:
            error = check_file(design)
            if error:
                errors.append(f"{concept_name}: {error}")

        for key in ("plans", "tasks"):
            for item in concept_data.get(key, []):
                error = check_file(item)
                if error:
                    errors.append(f"{concept_name}: {error}")

        for related in concept_data.get("related_concepts", []):
            if related not in concepts:
                errors.append(
                    f"{concept_name}: undefined related concept '{related}'"
                )

    if errors:
        print("INDEX CHECK FAILED")
        print("==================")
        for error in errors:
            print(f"- {error}")
        return 1

    print("INDEX CHECK PASSED")
    print("==================")
    print(f"Concepts: {len(concepts)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
