#!/usr/bin/env python3
from __future__ import annotations

import argparse
from dataclasses import dataclass
from datetime import UTC, datetime
import json
from pathlib import Path
import re
import sys
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT = SCRIPT_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.slow_query_demo_common import (  # noqa: E402
    CasePaths,
    DemoError,
    append_event,
    ensure_case_directories,
    read_json,
    resolve_case_paths,
    write_json,
)


ATOM_KEYWORDS: dict[str, set[str]] = {
    "missing_suitable_composite_index": {
        "missing",
        "composite",
        "index",
        "covering",
        "column",
        "order",
        "prefix",
        "access",
        "path",
    },
    "non_sargable_predicate": {
        "non",
        "sargable",
        "predicate",
        "cast",
        "expression",
        "function",
        "implicit",
        "rewrite",
        "indexable",
    },
    "stale_statistics": {
        "stale",
        "statistics",
        "stats",
        "cardinality",
        "estimate",
        "estimation",
        "misestimate",
        "planner",
        "selectivity",
        "selective",
        "distribution",
    },
    "data_skew_hotspot": {
        "data",
        "distribution",
        "skew",
        "hotspot",
        "long",
        "tail",
        "selectivity",
        "dense",
        "segment",
    },
}

ATOM_ALIASES: dict[str, set[str]] = {
    "missing_suitable_composite_index": {
        "missing_suitable_composite_index",
        "missing_composite_index",
        "wrong_index_shape",
        "index_shape_mismatch",
        "access_path_index_mismatch",
    },
    "non_sargable_predicate": {
        "non_sargable_predicate",
        "implicit_timestamp_cast_on_shipdate",
        "function_on_indexed_column",
        "expression_on_indexed_column",
        "predicate_rewrite_blocks_index",
    },
    "stale_statistics": {
        "stale_statistics",
        "stale_stats",
        "outdated_statistics",
        "missing_statistics",
        "cardinality_estimation_issue",
        "planner_misestimation",
    },
    "data_skew_hotspot": {
        "data_skew_hotspot",
        "hotspot_distribution",
        "data_distribution_shift",
        "segment_skew",
        "predicate_value_skew",
    },
}


@dataclass(frozen=True)
class JudgeResult:
    case_id: str
    truth_root_causes: list[str]
    predicted_root_causes: list[str]
    canonical_truth_root_causes: list[str]
    canonical_predicted_root_causes: list[str]
    relevance: str
    diagnosis_pass: bool
    repair_pass: bool
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "case_id": self.case_id,
            "truth_root_causes": self.truth_root_causes,
            "predicted_root_causes": self.predicted_root_causes,
            "canonical_truth_root_causes": self.canonical_truth_root_causes,
            "canonical_predicted_root_causes": self.canonical_predicted_root_causes,
            "relevance": self.relevance,
            "diagnosis_pass": self.diagnosis_pass,
            "repair_pass": self.repair_pass,
            "summary": self.summary,
        }


def normalize_label(value: str) -> str:
    value = value.strip().lower()
    value = re.sub(r"[\s\-]+", "_", value)
    value = re.sub(r"[^a-z0-9_]+", "_", value)
    value = re.sub(r"_+", "_", value).strip("_")
    return value


def normalize_label_list(value: Any) -> list[str]:
    if value is None:
        return []
    if isinstance(value, str):
        return [normalize_label(value)]
    if isinstance(value, list):
        labels: list[str] = []
        for item in value:
            if item is None:
                continue
            labels.append(normalize_label(str(item)))
        return labels
    return [normalize_label(str(value))]


def load_truth_root_causes(paths: CasePaths) -> list[str]:
    truth = read_json(paths.truth_json)
    if not isinstance(truth, dict):
        raise DemoError(f"truth.json must contain a JSON object: {paths.truth_json}")
    for key in ("co_primary_root_causes", "root_causes", "root_cause", "target_root_causes"):
        labels = normalize_label_list(truth.get(key))
        if labels:
            return labels
    return []


def load_predicted_root_causes(paths: CasePaths) -> tuple[list[str], str]:
    diagnosis = read_json(paths.diagnosis_json)
    if not isinstance(diagnosis, dict):
        raise DemoError(f"diagnosis.json must contain a JSON object: {paths.diagnosis_json}")
    summary = " ".join(
        str(diagnosis.get(key, "")).strip()
        for key in ("summary", "root_cause", "symptom")
        if str(diagnosis.get(key, "")).strip()
    )
    for key in ("root_causes", "predicted_root_causes", "root_cause", "predicted_root_cause"):
        labels = normalize_label_list(diagnosis.get(key))
        if labels:
            return labels, summary
    return [], summary


def canonicalize_label(label: str) -> str:
    normalized = normalize_label(label)
    for canonical, aliases in ATOM_ALIASES.items():
        if normalized == canonical or normalized in aliases:
            return canonical
    return normalized


def tokenize_text(text: str) -> set[str]:
    parts = re.split(r"[^a-z0-9]+", text.lower())
    return {part for part in parts if part}


def classify_relevance(
    *,
    truth_labels: list[str],
    predicted_labels: list[str],
    summary: str,
) -> tuple[str, list[str], list[str]]:
    canonical_truth = [canonicalize_label(label) for label in truth_labels]
    canonical_predicted = [canonicalize_label(label) for label in predicted_labels]

    if not canonical_truth or not canonical_predicted:
        return "missing", canonical_truth, canonical_predicted

    if set(canonical_predicted) & set(canonical_truth):
        return "family_match", canonical_truth, canonical_predicted

    summary_tokens = tokenize_text(summary)
    truth_keywords = set().union(*(ATOM_KEYWORDS.get(label, {label}) for label in canonical_truth))
    predicted_keywords = set().union(
        *(ATOM_KEYWORDS.get(label, tokenize_text(label.replace("_", " "))) for label in canonical_predicted)
    )

    if truth_keywords & predicted_keywords:
        return "mechanism_related", canonical_truth, canonical_predicted
    if truth_keywords & summary_tokens:
        return "mechanism_related", canonical_truth, canonical_predicted
    if summary_tokens & {"scan", "join", "planner", "estimate", "distribution", "index"}:
        return "partial", canonical_truth, canonical_predicted
    return "unrelated", canonical_truth, canonical_predicted


def load_repair_pass(paths: CasePaths) -> bool:
    if not paths.verdict_json.exists():
        return False
    verdict = read_json(paths.verdict_json)
    if not isinstance(verdict, dict):
        return False
    return bool(verdict.get("repair_pass"))


def judge_case(paths: CasePaths) -> JudgeResult:
    ensure_case_directories(paths)
    truth_labels = load_truth_root_causes(paths)
    predicted_labels, summary = load_predicted_root_causes(paths)
    relevance, canonical_truth, canonical_predicted = classify_relevance(
        truth_labels=truth_labels,
        predicted_labels=predicted_labels,
        summary=summary,
    )
    diagnosis_pass = relevance in {"family_match", "mechanism_related"}
    repair_pass = load_repair_pass(paths)
    case_id = paths.case_dir.name
    result = JudgeResult(
        case_id=case_id,
        truth_root_causes=truth_labels,
        predicted_root_causes=predicted_labels,
        canonical_truth_root_causes=canonical_truth,
        canonical_predicted_root_causes=canonical_predicted,
        relevance=relevance,
        diagnosis_pass=diagnosis_pass,
        repair_pass=repair_pass,
        summary=summary,
    )
    write_json(paths.judgement_json, result.to_dict())
    append_event(
        paths,
        actor="judge",
        action="judgement_complete",
        summary=f"relevance={relevance}, diagnosis_pass={diagnosis_pass}, repair_pass={repair_pass}",
        target=case_id,
        metadata={"judged_at": datetime.now(UTC).isoformat()},
    )
    return result


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Judge diagnosis relevance for a slow-query case.")
    parser.add_argument("case_dir", help="Path to the case directory.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        result = judge_case(resolve_case_paths(args.case_dir))
    except DemoError as exc:
        print(f"ERROR: {exc}")
        return 1
    print(json.dumps(result.to_dict(), indent=2, sort_keys=True))
    return 0 if result.diagnosis_pass else 2


if __name__ == "__main__":
    raise SystemExit(main())
