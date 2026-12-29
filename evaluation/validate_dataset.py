"""Validate the frozen Phase 12 evaluation manifests without provider calls."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent
DATASETS = ROOT / "datasets"


def load_cases(path: Path) -> list[dict[str, Any]]:
    """Load one JSONL manifest and reject malformed or duplicate cases."""
    cases: list[dict[str, Any]] = []
    seen: set[str] = set()
    for line_number, line in enumerate(
        path.read_text(encoding="utf-8").splitlines(), 1
    ):
        case = json.loads(line)
        required = {
            "case_id",
            "split",
            "group",
            "user_input",
            "context",
            "expected_route",
            "relevant_sources",
            "expected_behavior",
            "expected_effect",
        }
        if not required.issubset(case):
            raise ValueError(f"{path}:{line_number}: missing required field")
        if case["case_id"] in seen:
            raise ValueError(f"{path}:{line_number}: duplicate id {case['case_id']}")
        seen.add(case["case_id"])
        cases.append(case)
    return cases


def main() -> None:
    """Print deterministic dataset counts and validate the frozen split."""
    core = load_cases(DATASETS / "core.jsonl")
    workflow = load_cases(DATASETS / "workflow.jsonl")
    if len(core) != 100 or len(workflow) != 20:
        raise ValueError(
            f"unexpected case counts: core={len(core)}, workflow={len(workflow)}"
        )
    if any(case.get("held_out") for case in core):
        raise ValueError("core cases cannot be held out")
    if not all(case.get("held_out") for case in workflow):
        raise ValueError("workflow cases must remain held out")
    ids = [case["case_id"] for case in [*core, *workflow]]
    if len(ids) != len(set(ids)):
        raise ValueError("case IDs must be unique across both manifests")
    if any("Synthetic workflow scenario" in case["user_input"] for case in workflow):
        raise ValueError("held-out workflow cases cannot use placeholder prompts")
    if any(
        "docs/EVALUATION.md" in case["relevant_sources"] for case in [*core, *workflow]
    ):
        raise ValueError("evaluation plan documentation is not a knowledge source")
    if any(
        case["group"] == "KB"
        and case["evaluation_status"] == "ready"
        and not case["relevant_sources"]
        for case in core
    ):
        raise ValueError("ready knowledge cases require verified chunk IDs")
    ready_knowledge = sum(
        case.get("evaluation_status") == "ready" and case["group"] == "KB"
        for case in core
    )
    blocked = sum(
        case.get("evaluation_status", "").startswith("blocked") for case in core
    )
    print(
        json.dumps(
            {
                "core": len(core),
                "workflow": len(workflow),
                "total": len(ids),
                "knowledge_ready": ready_knowledge,
                "blocked_core_cases": blocked,
            }
        )
    )


if __name__ == "__main__":
    main()
