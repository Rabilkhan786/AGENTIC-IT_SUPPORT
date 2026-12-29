"""Run the bounded, evaluation-only RAG comparison and budget preflight."""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
import time
from pathlib import Path
from typing import Any

from it_support.rag.retrieval import format_citation, search_chunks, verify_documents
from it_support.workflow.graph import answer_question_async
from it_support.workflow.llm import get_llm
from it_support.workflow.state import IntentClassification
from langchain_core.callbacks import UsageMetadataCallbackHandler

KNOWLEDGE_GROUPS = {"KB", "ARAG"}
RETRIEVAL_ABLATIONS = (
    ("dense", "dense", True),
    ("sparse", "sparse", True),
    ("hybrid", "hybrid", True),
    ("hybrid_no_rerank", "hybrid", False),
)


def _checkpoint_identity(
    cases: list[dict[str, Any]], system: str, ablation: str
) -> str:
    """Identify the dataset, runner mode and retrieval configuration of a run."""
    from it_support.config.settings import get_config

    payload = {
        "cases": [
            {
                key: case.get(key)
                for key in ("case_id", "user_input", "relevant_sources")
            }
            for case in cases
        ],
        "system": system,
        "ablation": ablation,
        "retrieval_ablations": RETRIEVAL_ABLATIONS,
        "config": get_config(),
    }
    encoded = json.dumps(payload, sort_keys=True, default=str).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _load_checkpoint(
    checkpoint: Path | None, identity: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Load a checkpoint only when it belongs to the exact current run."""
    if checkpoint is None or not checkpoint.is_file():
        return [], []
    try:
        payload = json.loads(checkpoint.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return [], []
    if payload.get("checkpoint_identity") != identity:
        return [], []
    return list(payload.get("records", [])), list(payload.get("ablations", []))


def load_cases(dataset_dir: Path, dataset: str = "all") -> list[dict[str, Any]]:
    """Load both frozen manifests without changing their labels."""
    cases: list[dict[str, Any]] = []
    names = {
        "all": ("core.jsonl", "workflow.jsonl"),
        "core": ("core.jsonl",),
        "workflow": ("workflow.jsonl",),
    }[dataset]
    for name in names:
        path = dataset_dir / name
        with path.open(encoding="utf-8") as file:
            cases.extend(json.loads(line) for line in file if line.strip())
    return cases


def load_references(path: Path) -> dict[str, dict[str, Any]]:
    """Load the independently validated reference rows."""
    return {
        row["case_id"]: row
        for row in (
            json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()
        )
    }


def knowledge_cases(
    cases: list[dict[str, Any]], references: dict[str, dict[str, Any]] | None = None
) -> list[dict[str, Any]]:
    """Select only cases comparable by Basic and Agentic RAG."""
    selected = [case for case in cases if case.get("group") in KNOWLEDGE_GROUPS]
    if references is None:
        return selected
    return [
        {**case, **references[case["case_id"]]}
        for case in selected
        if case["case_id"] in references
    ]


def estimate_provider_calls(case_count: int, limit: int = 200) -> dict[str, int]:
    """Estimate calls before live work, including judges and worst-case reserves.

    The lower bound counts one Basic generation, two successful Agentic model
    calls, three Ragas judge calls, and the Pinecone requests needed by the four
    ablations. The reserve accounts for one adaptive Agentic refinement and one
    configured retry for each model call.
    """
    model_and_judge_calls = 1 + 2 + 4
    ablation_retrieval_calls = 1 + 1 + 2 + 3
    lower_bound = case_count * (model_and_judge_calls + ablation_retrieval_calls)
    adaptive_reserve = case_count * 4
    retry_reserve = case_count * model_and_judge_calls
    guarded_total = lower_bound + adaptive_reserve + retry_reserve
    return {
        "limit": limit,
        "total_lower_bound": lower_bound,
        "guarded_total_with_adaptive_and_retries": guarded_total,
        "additional_required": max(0, lower_bound - limit),
        "guarded_additional_required": max(0, guarded_total - limit),
    }


def _prompt(question: str, contexts: list[str]) -> str:
    """Build the evaluation-only Basic RAG prompt from retrieved text."""
    evidence = "\n\n".join(contexts) or "No verified company evidence was retrieved."
    return (
        "Answer the employee question using only the company evidence below. "
        "If it is insufficient, say so clearly and do not invent a procedure.\n\n"
        f"Question: {question}\n\nEvidence:\n{evidence}"
    )


def run_basic(case: dict[str, Any], rerank: bool | None = None) -> dict[str, Any]:
    """Run one evaluation-only Basic RAG case outside the production graph."""
    started = time.perf_counter()
    retrieval_started = time.perf_counter()
    documents = search_chunks(case["user_input"], rerank=rerank)
    documents, failed = verify_documents(documents)
    retrieval_ms = (time.perf_counter() - retrieval_started) * 1000
    contexts = [document.page_content for document in documents]
    usage = UsageMetadataCallbackHandler()
    model_started = time.perf_counter()
    response = get_llm().invoke(
        _prompt(case["user_input"], contexts),
        config={"callbacks": [usage]},
    )
    model_ms = (time.perf_counter() - model_started) * 1000
    retrieved_ids = [document.metadata.get("chunk_id") for document in documents]
    expected_ids = {
        source for source in case.get("relevant_sources", []) if isinstance(source, str)
    }
    if failed:
        status = "failed"
        quality_reason = "source_verification_failed"
    elif not expected_ids:
        status = "blocked"
        quality_reason = "verified_relevance_labels_unavailable"
    elif not expected_ids.intersection(retrieved_ids):
        status = "failed"
        quality_reason = "retrieved_evidence_did_not_match_reference"
    else:
        status = "passed"
        quality_reason = "retrieved_evidence_matched_reference"
    return {
        "case_id": case["case_id"],
        "user_input": case["user_input"],
        "reference_answer": case.get("reference_answer"),
        "system": "basic_rag",
        "status": status,
        "quality_reason": quality_reason,
        "answer": str(response.content),
        "retrieved_contexts": contexts,
        "retrieved_ids": retrieved_ids,
        "citations": [format_citation(document) for document in documents],
        "latency_ms": {
            "total": (time.perf_counter() - started) * 1000,
            "retrieval": retrieval_ms,
            "model": model_ms,
        },
        "usage": usage.usage_metadata,
    }


def run_retrieval_ablation(
    case: dict[str, Any],
    *,
    name: str,
    mode: str,
    rerank: bool,
) -> dict[str, Any]:
    """Run one existing retrieval mode and calculate labels when they are valid."""
    started = time.perf_counter()
    documents = search_chunks(case["user_input"], mode=mode, rerank=rerank)
    documents, failed = verify_documents(documents)
    retrieved_ids = [document.metadata.get("chunk_id") for document in documents]
    labels = [str(source) for source in case.get("relevant_sources", [])]
    usable_labels = bool(labels) and all(
        source != "docs/EVALUATION.md" for source in labels
    )
    relevant = set(labels) if usable_labels else set()
    hits = [
        index for index, chunk_id in enumerate(retrieved_ids) if chunk_id in relevant
    ]
    recall = len(set(retrieved_ids) & relevant) / len(relevant) if relevant else None
    mrr = 1 / (hits[0] + 1) if hits else (0.0 if relevant else None)
    return {
        "case_id": case["case_id"],
        "ablation": name,
        "retrieval_mode": mode,
        "reranker_enabled": rerank,
        "status": "failed" if failed else "passed",
        "retrieved_ids": retrieved_ids,
        "recall_at_5": recall,
        "mrr": mrr,
        "retrieval_latency_ms": (time.perf_counter() - started) * 1000,
        "limitations": [] if usable_labels else ["verified chunk labels unavailable"],
    }


def run_ragas_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Evaluate captured answers with only metrics supported by their fields."""
    applicable = [
        {
            "user_input": record["user_input"],
            "response": record["answer"],
            "retrieved_contexts": record["retrieved_contexts"],
            "reference": record.get("reference_answer"),
        }
        for record in records
        if record.get("answer") and record.get("retrieved_contexts")
    ]
    if not applicable:
        return {
            "status": "not_applicable",
            "faithfulness": None,
            "answer_relevancy": None,
            "context_precision": None,
            "context_recall": None,
            "judge_calls": 0,
        }
    from it_support.config.settings import get_config, get_settings
    from langchain_groq import ChatGroq
    from pydantic import SecretStr
    from ragas import EvaluationDataset, evaluate
    from ragas.llms import LangchainLLMWrapper
    from ragas.metrics import (
        AnswerRelevancy,
        ContextPrecision,
        ContextRecall,
        Faithfulness,
    )
    from ragas.run_config import RunConfig

    settings = get_settings()
    llm_config = get_config()["llm"]
    judge_llm = ChatGroq(
        model=llm_config["model"],
        temperature=llm_config["temperature"],
        max_tokens=2048,
        max_retries=0,
        timeout=30,
        api_key=SecretStr(settings.groq_api_key or ""),
    )

    try:
        result = evaluate(
            EvaluationDataset.from_list(applicable),
            metrics=[
                Faithfulness(),
                AnswerRelevancy(),
                ContextPrecision(),
                ContextRecall(),
            ],
            llm=LangchainLLMWrapper(judge_llm),
            raise_exceptions=False,
            run_config=RunConfig(timeout=30, max_retries=0, max_workers=1),
            batch_size=1,
        )
    except Exception as error:  # noqa: BLE001
        return {
            "status": "blocked",
            "faithfulness": None,
            "answer_relevancy": None,
            "context_precision": None,
            "context_recall": None,
            "judge_calls": 0,
            "errors": [type(error).__name__],
        }
    scores = result.to_pandas().mean(numeric_only=True).to_dict()
    required_metrics = (
        "faithfulness",
        "answer_relevancy",
        "context_precision",
        "context_recall",
    )
    if not all(
        isinstance(scores.get(metric), (int, float))
        and math.isfinite(float(scores[metric]))
        for metric in required_metrics
    ):
        return {
            "status": "blocked",
            **{metric: None for metric in required_metrics},
            "judge_calls": len(applicable) * 4,
            "errors": ["incomplete_or_rate_limited_judging"],
        }
    return {
        "status": "measured",
        "faithfulness": scores.get("faithfulness"),
        "answer_relevancy": scores.get("answer_relevancy"),
        "context_precision": scores.get("context_precision"),
        "context_recall": scores.get("context_recall"),
        "judge_calls": len(applicable) * 4,
    }


def _error_record(
    case: dict[str, Any], system: str, error: Exception
) -> dict[str, Any]:
    """Persist a provider failure without turning it into a passing result."""
    return {
        "case_id": case["case_id"],
        "user_input": case["user_input"],
        "reference_answer": case.get("reference_answer"),
        "system": system,
        "status": "error",
        "answer": None,
        "retrieved_contexts": [],
        "retrieved_ids": [],
        "citations": [],
        "latency_ms": {},
        "usage": {},
        "errors": [type(error).__name__],
    }


async def run_agentic(case: dict[str, Any]) -> dict[str, Any]:
    """Run one knowledge case through the existing bounded Agentic RAG graph."""
    started = time.perf_counter()
    usage = UsageMetadataCallbackHandler()
    result = await answer_question_async(
        case["user_input"],
        thread_id=f"evaluation/{case['case_id']}",
        employee_id="synthetic-evaluation",
        route="KNOWLEDGE",
        classification=IntentClassification(route="KNOWLEDGE"),
        trace_config={"callbacks": [usage]},
    )
    return {
        "case_id": case["case_id"],
        "user_input": case["user_input"],
        "reference_answer": case.get("reference_answer"),
        "system": "agentic_rag",
        "status": "passed" if result.get("status") == "answered" else "failed",
        "answer": result.get("answer"),
        "retrieved_contexts": [
            passage.page_content for passage in result.get("passages", [])
        ],
        "retrieved_ids": [
            passage.metadata.get("chunk_id") for passage in result.get("passages", [])
        ],
        "citations": result.get("citations", []),
        "observed_route": result.get("route"),
        "latency_ms": {"total": (time.perf_counter() - started) * 1000},
        "usage": usage.usage_metadata,
    }


def _plan(dataset_dir: Path, dataset: str, limit: int) -> dict[str, Any]:
    """Create a no-provider execution plan and expose its budget honestly."""
    cases = load_cases(dataset_dir, dataset)
    references = load_references(Path(__file__).with_name("references.jsonl"))
    selected = knowledge_cases(cases, references)
    estimate = estimate_provider_calls(len(selected), limit)
    return {
        "cases_total": len(cases),
        "knowledge_cases": len(selected),
        "reference_cases": len(references),
        "behavioral_cases": len(cases) - len(selected),
        "systems": ["basic_rag", "agentic_rag"],
        "retrieval_ablations": [name for name, _, _ in RETRIEVAL_ABLATIONS],
        "ragas_metrics": [
            "faithfulness",
            "answer_relevancy",
            "context_precision",
            "context_recall",
        ],
        "not_applicable_metrics": [],
        "budget": estimate,
        "execution": "blocked_by_budget"
        if estimate["total_lower_bound"] > limit
        else "permitted",
        "limitations": [
            "unreferenced knowledge and workflow cases remain outside numeric RAG metrics",
            "workflow cases require existing behavioral tests",
            "LangSmith authorization is independent of local measurements",
        ],
    }


async def _execute(
    cases: list[dict[str, Any]],
    system: str,
    ablation: str,
    checkpoint: Path | None = None,
) -> dict[str, Any]:
    """Execute permitted knowledge cases and return local metrics."""
    references = load_references(Path(__file__).with_name("references.jsonl"))
    selected = knowledge_cases(cases, references)
    identity = _checkpoint_identity(selected, system, ablation)
    records, ablations = _load_checkpoint(checkpoint, identity)
    record_keys = {(row.get("case_id"), row.get("system")) for row in records}
    ablation_keys = {(row.get("case_id"), row.get("ablation")) for row in ablations}

    def save_checkpoint() -> None:
        if checkpoint:
            checkpoint.parent.mkdir(parents=True, exist_ok=True)
            checkpoint.write_text(
                json.dumps(
                    {
                        "checkpoint_identity": identity,
                        "records": records,
                        "ablations": ablations,
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )

    for case in selected:
        if (
            system in {"basic", "both"}
            and (case["case_id"], "basic_rag") not in record_keys
        ):
            try:
                records.append(run_basic(case))
            except Exception as error:  # noqa: BLE001
                records.append(_error_record(case, "basic_rag", error))
            record_keys.add((case["case_id"], "basic_rag"))
            save_checkpoint()
        if (
            system in {"agentic", "both"}
            and (case["case_id"], "agentic_rag") not in record_keys
        ):
            try:
                records.append(await run_agentic(case))
            except Exception as error:  # noqa: BLE001
                records.append(_error_record(case, "agentic_rag", error))
            record_keys.add((case["case_id"], "agentic_rag"))
            save_checkpoint()
        if ablation == "all":
            for name, mode, rerank in RETRIEVAL_ABLATIONS:
                if (case["case_id"], name) in ablation_keys:
                    continue
                try:
                    ablations.append(
                        run_retrieval_ablation(
                            case, name=name, mode=mode, rerank=rerank
                        )
                    )
                except Exception as error:  # noqa: BLE001
                    ablations.append(
                        {
                            "case_id": case["case_id"],
                            "ablation": name,
                            "status": "error",
                            "errors": [type(error).__name__],
                        }
                    )
                ablation_keys.add((case["case_id"], name))
                save_checkpoint()
    return {
        "cases_executed": len(records),
        "records": records,
        "ablations": ablations,
        "ragas": run_ragas_metrics(records),
    }


def main() -> int:
    """Run a safe dry-run plan or refuse live work that exceeds the allowance."""
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", choices=("all", "core", "workflow"), default="all")
    parser.add_argument(
        "--system", choices=("basic", "agentic", "both"), default="both"
    )
    parser.add_argument("--ablation", choices=("none", "all"), default="all")
    parser.add_argument("--max-provider-calls", type=int, default=600)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    dataset_dir = Path(__file__).with_name("datasets")
    plan = _plan(dataset_dir, args.dataset, args.max_provider_calls)
    if args.dry_run or not args.live:
        payload = plan
    elif (
        plan["budget"]["guarded_total_with_adaptive_and_retries"]
        > args.max_provider_calls
    ):
        payload = {**plan, "status": "blocked_before_provider_calls"}
    else:
        payload = {
            **plan,
            **asyncio.run(
                _execute(
                    load_cases(dataset_dir, args.dataset),
                    args.system,
                    args.ablation,
                    args.output,
                )
            ),
        }
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    else:
        print(json.dumps(payload, indent=2))
    if args.live and payload.get("status") == "blocked_before_provider_calls":
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
