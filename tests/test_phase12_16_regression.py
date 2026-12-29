"""Offline checks for evaluation artifacts and sanitized observability."""

import asyncio
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from it_support.observability import tracing
from it_support.observability.tracing import (
    sanitize_trace_text,
    synthetic_trace_config,
)
from langchain_core.documents import Document


def test_backend_lifespan_preloads_dense_embeddings(monkeypatch) -> None:
    """Backend startup warms the cached embedding model before requests."""
    from it_support import main

    calls: list[bool] = []
    monkeypatch.setattr(main, "get_dense_embeddings", lambda: calls.append(True))

    async def run_lifespan() -> None:
        async with main.app.router.lifespan_context(main.app):
            pass

    asyncio.run(run_lifespan())
    assert calls == [True]


def test_trace_sanitizer_redacts_credentials() -> None:
    """Synthetic trace text cannot retain a credential-shaped value."""
    cleaned = sanitize_trace_text("token=not-a-real-token password=hunter2")
    assert "not-a-real-token" not in cleaned
    assert "hunter2" not in cleaned
    assert "[REDACTED]" in cleaned


def test_synthetic_trace_config_has_no_employee_payload() -> None:
    """Tracing metadata contains only the approved synthetic case marker."""
    config = synthetic_trace_config("KB-01")
    assert config["metadata"] == {"evaluation_case_id": "KB-01"}
    assert config["tags"] == ["synthetic-evaluation"]


def test_langsmith_tracer_hides_workflow_payloads(monkeypatch) -> None:
    """LangSmith receives neither workflow inputs nor outputs."""
    captured: dict[str, object] = {}

    class FakeClient:
        def __init__(self, **kwargs) -> None:
            captured.update(kwargs)

    monkeypatch.setattr(tracing, "Client", FakeClient)
    tracing.build_synthetic_tracer()
    assert captured["hide_inputs"] is True
    assert captured["hide_outputs"] is True


def test_phase12_dataset_files_exist() -> None:
    """Both core and held-out workflow datasets are checked in."""
    root = Path(__file__).parents[1] / "evaluation" / "datasets"
    assert (root / "core.jsonl").is_file()
    assert (root / "workflow.jsonl").is_file()


def test_phase12_dataset_validator_passes() -> None:
    """The checked-in manifests satisfy the executable dataset contract."""
    root = Path(__file__).parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "evaluation" / "validate_dataset.py")],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    assert '"total": 120' in result.stdout
    assert '"knowledge_ready": 8' in result.stdout
    assert '"blocked_core_cases": 16' in result.stdout


def test_reference_provenance_validator_passes() -> None:
    """Reference rows match active local sources and chunk-ID hashes."""
    root = Path(__file__).parents[1]
    result = subprocess.run(
        [sys.executable, str(root / "evaluation" / "validate_references.py")],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    assert '"references": 8' in result.stdout


def test_evaluation_runner_selects_knowledge_cases_and_budget() -> None:
    """The runner plans only comparable knowledge cases and counts judges."""
    root = Path(__file__).parents[1]
    result = subprocess.run(
        [
            sys.executable,
            str(root / "evaluation" / "run_evaluation.py"),
            "--dry-run",
            "--dataset",
            "all",
        ],
        cwd=root,
        capture_output=True,
        text=True,
        check=True,
    )
    assert '"cases_total": 120' in result.stdout
    assert '"knowledge_cases": 8' in result.stdout
    assert '"total_lower_bound": 112' in result.stdout
    assert '"additional_required": 0' in result.stdout


def test_grounded_workflow_result_preserves_passages_for_evaluation() -> None:
    """Successful Agentic RAG results retain the evidence used to answer."""
    from it_support.workflow import nodes

    passage = Document(page_content="Synthetic evidence", metadata={"chunk_id": "c1"})
    with (
        patch("it_support.workflow.nodes.grade_node", return_value={"grade": "GOOD"}),
        patch(
            "it_support.workflow.nodes.generate_node",
            return_value={"status": "answered", "answer": "Answer", "citations": []},
        ),
    ):
        result = nodes._grade_generate_or_fallback({"passages": [passage]})

    assert result["passages"] == [passage]


def test_basic_rag_does_not_pass_irrelevant_retrieval(monkeypatch) -> None:
    """Basic RAG marks a known reference mismatch as a failed evaluation."""
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "evaluation"))
    import run_evaluation

    passage = Document(
        page_content="Wrong evidence",
        metadata={
            "chunk_id": "wrong#1",
            "file_name": "wrong.md",
            "anchor": "Section 1",
            "page_number": None,
            "content_hash": "hash",
        },
    )

    class FakeLLM:
        def invoke(self, prompt, config=None):
            return type("Response", (), {"content": "Answer"})()

    fake_llm = FakeLLM()
    case = {
        "case_id": "KB-TEST",
        "user_input": "Synthetic question",
        "relevant_sources": ["expected#1"],
    }
    with (
        patch("run_evaluation.search_chunks", return_value=[passage]),
        patch(
            "run_evaluation.verify_documents",
            return_value=([passage], False),
        ),
        patch("run_evaluation.get_llm", return_value=fake_llm),
    ):
        result = run_evaluation.run_basic(case)

    assert result["status"] == "failed"
    assert result["quality_reason"] == "retrieved_evidence_did_not_match_reference"


def test_evaluation_checkpoint_identity_rejects_changed_runs(monkeypatch) -> None:
    """A checkpoint from another dataset or mode cannot be resumed silently."""
    monkeypatch.syspath_prepend(str(Path(__file__).parents[1] / "evaluation"))
    import run_evaluation

    cases = [{"case_id": "KB-01", "user_input": "VPN?", "relevant_sources": []}]
    identity = run_evaluation._checkpoint_identity(cases, "basic", "none")
    checkpoint = Path("checkpoint-test.json")
    checkpoint.write_text(
        '{"checkpoint_identity": "old", "records": [{"case_id": "KB-01"}], '
        '"ablations": []}',
        encoding="utf-8",
    )
    try:
        records, ablations = run_evaluation._load_checkpoint(checkpoint, identity)
    finally:
        checkpoint.unlink()

    assert records == []
    assert ablations == []


def test_invalid_routing_issue_becomes_safe_clarification() -> None:
    """Malformed model issue IDs cannot reach persistence as a new issue."""
    from it_support.conversations import _normalize_routing_issue

    routing, invalid = _normalize_routing_issue(
        {"route": "ACTION", "issue_id": "not-a-uuid", "case_intent": "incident"}
    )

    assert invalid is True
    assert routing["route"] == "CLARIFY"
    assert routing["issue_id"] is None
    assert routing["classification"] is None


def test_vague_incident_is_clarified_before_action() -> None:
    """An incident without a missing fact cannot enter action processing."""
    from it_support.workflow import nodes
    from it_support.workflow.state import IntentClassification

    fake_llm = MagicMock()
    fake_llm.with_structured_output.return_value.invoke.return_value = (
        IntentClassification(route="ACTION", case_intent="incident")
    )
    with patch("it_support.workflow.nodes.get_llm", return_value=fake_llm):
        result = nodes.classify_node(
            {"question": "I need help troubleshooting a Windows issue:"}
        )

    assert result["route"] == "CLARIFY"
    assert result["missing_facts"] == ["the exact symptom or error message"]


def test_detailed_incident_can_continue_to_troubleshooting() -> None:
    """A concrete symptom and attempt are not downgraded to generic clarification."""
    from it_support.workflow import nodes
    from it_support.workflow.state import IntentClassification

    fake_llm = MagicMock()
    fake_llm.with_structured_output.return_value.invoke.return_value = (
        IntentClassification(
            route="ACTION",
            case_intent="incident",
            facts={"symptom": "VPN error 809"},
            attempt="Restarted the VPN client and it still fails",
        )
    )
    with patch("it_support.workflow.nodes.get_llm", return_value=fake_llm):
        result = nodes.classify_node(
            {"question": "VPN error 809 still fails after restart"}
        )

    assert result["route"] == "KNOWLEDGE"


def test_detailed_follow_up_is_not_repeatedly_clarified() -> None:
    """Concrete symptom details proceed even when the model extracts no facts."""
    from it_support.workflow import nodes
    from it_support.workflow.state import IntentClassification

    fake_llm = MagicMock()
    fake_llm.with_structured_output.return_value.invoke.return_value = (
        IntentClassification(route="ACTION", case_intent="incident")
    )
    with patch("it_support.workflow.nodes.get_llm", return_value=fake_llm):
        result = nodes.classify_node(
            {
                "question": (
                    "My Windows 11 laptop shows Wi-Fi connected, but no websites "
                    "open. Other devices work."
                )
            }
        )

    assert result["route"] == "KNOWLEDGE"


def test_follow_up_reuses_one_active_issue() -> None:
    """A failed attempt continues the only active issue in the conversation."""
    from it_support.conversations import _is_issue_follow_up

    assert _is_issue_follow_up("I tried that, but it still does not work")
    assert _is_issue_follow_up("I already restarted the Wi-Fi adapter")
    assert not _is_issue_follow_up("I have a new printer issue")


def test_status_request_can_select_one_owned_issue() -> None:
    """A status question can reuse the only non-cancelled owned issue."""
    from it_support.conversations import _select_status_issue

    issues = [{"id": "issue-1", "status": "open"}]
    selected, ambiguous = _select_status_issue(issues)

    assert selected == "issue-1"
    assert ambiguous is False


def test_mcp_requires_explicit_external_request() -> None:
    """Normal troubleshooting does not activate MCP discovery."""
    from it_support.workflow.nodes import _explicit_mcp_request

    assert _explicit_mcp_request("My Windows Wi-Fi is not working") is False
    assert _explicit_mcp_request("Create a GitHub issue for this escalation") is True
