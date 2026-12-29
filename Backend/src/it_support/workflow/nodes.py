"""Nodes that route, remember, retrieve and generate grounded answers."""

import json
import logging
from functools import lru_cache
from typing import Any, cast

from langchain.agents import create_agent
from langchain.agents.middleware import (
    ModelCallLimitMiddleware,
    ToolCallLimitMiddleware,
    ToolCallRequest,
    ToolRetryMiddleware,
    wrap_tool_call,
)
from langchain_core.documents import Document
from langchain_core.messages import AIMessage, ToolMessage
from langgraph.runtime import Runtime

from it_support.config.settings import get_config
from it_support.rag.retrieval import format_citation, search_chunks, verify_documents
from it_support.workflow.llm import get_llm
from it_support.workflow.prompts import (
    TROUBLESHOOTING_SYSTEM_PROMPT,
    answer_prompt,
    grading_prompt,
    routing_prompt,
)
from it_support.workflow.state import (
    Citation,
    GroundedAnswer,
    IntentClassification,
    RelevanceGrade,
    ToolContext,
    WorkflowState,
)

logger = logging.getLogger(__name__)

RETRIEVAL_FAILED = "retrieval_failed"
NO_VERIFIED_EVIDENCE = "no_verified_evidence"
EVIDENCE_RETRIEVED = "evidence_retrieved"
GRADING_FAILED = "grading_failed"
CONFLICTING_GUIDANCE = "conflicting_guidance"
INSUFFICIENT_EVIDENCE = "insufficient_evidence"
NO_SUPPORTING_EVIDENCE = "no_supporting_evidence"
ANSWER_GENERATION_FAILED = "answer_generation_failed"
SOURCE_VERIFICATION_FAILED = "source_verification_failed"
INVALID_SUPPORTING_IDS = "invalid_supporting_ids"
INVALID_CITATION_IDS = "invalid_citation_ids"
UNCITED_ANSWER = "uncited_answer"
GROUNDED_ANSWER = "grounded_answer"
ROUTING_FAILED = "routing_failed"
PUBLIC_SEARCH_FAILED = "public_search_failed"
PUBLIC_SEARCH_UNCONFIGURED = "public_search_unconfigured"
PUBLIC_QUERY_REJECTED = "public_query_rejected"
NO_VERIFIED_PUBLIC_EVIDENCE = "no_verified_public_evidence"
MCP_UNAVAILABLE = "mcp_unavailable"


def _contextual_question(state: WorkflowState) -> str:
    """Combine the message with the selected issue context for online retrieval."""
    context = state.get("issue_context", "none")
    if context == "none":
        return state["question"]
    return f"{state['question']}\nConfirmed issue context: {context}"


def _issue_list(state: WorkflowState) -> str:
    """Render only server-selected issue summaries for the classifier."""
    return (
        "\n".join(
            f"{issue['id']}: {issue['summary']} ({issue['status']})"
            for issue in state.get("open_issues", [])
        )
        or "none"
    )


def classify_node(state: WorkflowState) -> dict[str, Any]:
    """Classify the message and constrain any selected issue to owned input."""
    existing_classification = state.get("classification")
    existing_route = state.get("route")
    if existing_classification is not None and existing_route:
        missing_facts = list(state.get("missing_facts") or [])
        if not missing_facts and existing_classification.missing_fact:
            missing_facts = [existing_classification.missing_fact]
        return {
            "route": existing_route,
            "issue_id": state.get("issue_id"),
            "classification": existing_classification,
            "missing_facts": missing_facts,
            "status": "limited",
        }
    try:
        classifier = get_llm().with_structured_output(
            IntentClassification,
            method="json_schema",
            strict=True,
        )
        result = cast(
            IntentClassification,
            classifier.invoke(
                routing_prompt(
                    state["question"],
                    state.get("issue_context", "none"),
                    _issue_list(state),
                )
            ),
        )
    except Exception:  # noqa: BLE001
        return {
            "route": "CLARIFY",
            "status": "error",
            "reason_code": ROUTING_FAILED,
            "missing_facts": ["which issue needs help"],
            "answer": "Which IT issue would you like help with?",
        }

    allowed_ids = {issue["id"] for issue in state.get("open_issues", [])}
    question_is_open_ended = state["question"].rstrip().endswith(":")
    if (
        result.route == "ACTION"
        and result.case_intent == "incident"
        and not result.missing_fact
        and (
            question_is_open_ended
            or (
                state.get("issue_context", "none") == "none"
                and not result.facts
                and not result.attempt
                and not _has_troubleshooting_detail(state["question"])
            )
        )
    ):
        result = result.model_copy(
            update={
                "route": "CLARIFY",
                "missing_fact": "the exact symptom or error message",
            }
        )
    elif (
        result.route == "ACTION"
        and result.case_intent == "incident"
        and result.requested_operation == "none"
        and not result.handoff_requested
    ):
        result = result.model_copy(update={"route": "KNOWLEDGE"})
    selected_issue = result.issue_id if result.issue_id in allowed_ids else None
    return {
        "route": result.route,
        "issue_id": selected_issue,
        "classification": result,
        "missing_facts": [result.missing_fact] if result.missing_fact else [],
        "status": "limited",
    }


def select_issue_context_node(state: WorkflowState) -> dict[str, Any]:
    """Expose only the classifier-selected issue context to later nodes."""
    selected_id = state.get("issue_id")
    for issue in state.get("open_issues", []):
        if issue.get("id") == selected_id:
            return {"issue_context": issue.get("context", "none")}
    return {"issue_context": state.get("issue_context", "none")}


def direct_node(state: WorkflowState) -> dict[str, Any]:
    """Answer direct conversation without invoking retrieval."""
    return {
        "status": "answered",
        "answer": "Hello! Tell me what IT issue or question I can help with.",
        "reason_code": "direct_response",
        "citations": [],
    }


def clarify_node(state: WorkflowState) -> dict[str, Any]:
    """Ask one focused question when routing lacks a safe next step."""
    if state.get("reason_code") == ROUTING_FAILED:
        return {
            "status": "error",
            "answer": "I could not classify that request right now. Please try again.",
            "reason_code": ROUTING_FAILED,
            "citations": [],
        }
    missing = state.get("missing_facts", [])
    question = missing[0] if missing else "which issue needs help"
    punctuation = "" if question.endswith(("?", ".")) else "?"
    return {
        "status": "limited",
        "answer": f"Could you tell me {question}{punctuation}",
        "reason_code": "clarification_needed",
        "citations": [],
    }


_QUERY_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "for",
        "how",
        "i",
        "in",
        "is",
        "it",
        "me",
        "my",
        "of",
        "on",
        "or",
        "the",
        "to",
        "with",
    }
)


def _query_tokens(query: str) -> frozenset[str]:
    """Extract order-independent meaningful tokens for duplicate-query checks."""
    import re

    tokens = re.findall(r"[a-z0-9]+", query.lower())
    filtered = frozenset(token for token in tokens if token not in _QUERY_STOPWORDS)
    return filtered or frozenset(tokens)


def _has_troubleshooting_detail(question: str) -> bool:
    """Recognize concrete symptoms so a follow-up answer can proceed safely."""
    import re

    words = re.findall(r"[a-z0-9]+", question.lower())
    detail_markers = {
        "after",
        "connected",
        "crash",
        "error",
        "fails",
        "message",
        "other",
        "restart",
        "restarted",
        "says",
        "shows",
        "still",
    }
    return len(words) >= 6 and bool(detail_markers.intersection(words))


def _explicit_mcp_request(question: str) -> bool:
    """Enable MCP discovery only for an explicit external-service request."""
    normalized = question.lower()
    return any(
        marker in normalized
        for marker in (
            "github",
            "mcp",
            "external repository",
            "external service",
        )
    )


@wrap_tool_call
def _prevent_duplicate_search(
    request: ToolCallRequest,
    handler: Any,
) -> Any:
    """Skip identical or word-reordered repeated searches within one agent run."""
    tool_call = request.tool_call
    if tool_call.get("name") == "search_knowledge_base":
        raw_query = str((tool_call.get("args") or {}).get("question", ""))
        tokens = _query_tokens(raw_query)
        if tokens:
            messages = request.state.get("messages", []) if request.state else []
            current_id = tool_call.get("id")
            for message in messages:
                if not isinstance(message, AIMessage):
                    continue
                for prior in message.tool_calls or []:
                    if prior.get("name") != "search_knowledge_base":
                        continue
                    if current_id is not None and prior.get("id") == current_id:
                        continue
                    prior_tokens = _query_tokens(
                        str((prior.get("args") or {}).get("question", ""))
                    )
                    if prior_tokens and tokens == prior_tokens:
                        return ToolMessage(
                            content=json.dumps(
                                {
                                    "sources": [],
                                    "count": 0,
                                    "reason_code": "duplicate_query_skipped",
                                }
                            ),
                            tool_call_id=str(current_id or ""),
                            name="search_knowledge_base",
                        )
    return handler(request)


@lru_cache(maxsize=4)
def create_troubleshooting_agent(mcp_tools: tuple[Any, ...] = ()) -> Any:
    """Build the single reusable bounded agent for ACTION investigations."""
    from it_support.tools import REGISTERED_TOOLS

    tools = [*REGISTERED_TOOLS, *mcp_tools]
    phase9_config = get_config()["phase9"]
    return create_agent(
        model=get_llm(),
        tools=tools,
        context_schema=ToolContext,
        middleware=cast(
            Any,
            [
                ModelCallLimitMiddleware(
                    run_limit=int(phase9_config["max_model_calls"])
                ),
                ToolCallLimitMiddleware(
                    run_limit=int(phase9_config["max_diagnostic_calls"])
                ),
                ToolRetryMiddleware(max_retries=int(phase9_config["max_retries"])),
                _prevent_duplicate_search,
            ],
        ),
        system_prompt=TROUBLESHOOTING_SYSTEM_PROMPT,
    )


def _parse_tool_message_dict(message: ToolMessage) -> dict[str, Any] | None:
    """Decode one non-error ToolMessage payload when it is a JSON object."""
    if getattr(message, "status", None) == "error":
        return None
    content = getattr(message, "content", None)
    if isinstance(content, str):
        try:
            content = json.loads(content)
        except json.JSONDecodeError:
            return None
    return content if isinstance(content, dict) else None


def _collect_verified_passages(
    messages: list[Any],
) -> tuple[list[Document], bool]:
    """Extract deduplicated verified Document passages and tool-error flag."""
    passages_by_id: dict[str, Document] = {}
    tool_error = False
    for message in messages:
        if not isinstance(message, ToolMessage):
            continue
        if message.name != "search_knowledge_base":
            continue
        if getattr(message, "status", None) == "error":
            tool_error = True
            continue
        payload = _parse_tool_message_dict(message)
        if payload is None:
            tool_error = True
            continue
        sources = payload.get("sources")
        if not isinstance(sources, list):
            continue
        for source in sources:
            if not isinstance(source, dict):
                continue
            chunk_id = source.get("chunk_id")
            file_name = source.get("file_name")
            anchor = source.get("anchor")
            content_hash = source.get("content_hash")
            content = source.get("content")
            if (
                isinstance(chunk_id, str)
                and chunk_id
                and isinstance(file_name, str)
                and file_name
                and isinstance(anchor, str)
                and anchor
                and isinstance(content_hash, str)
                and content_hash
                and isinstance(content, str)
                and content.strip()
            ):
                page_number = source.get("page_number")
                metadata: dict[str, Any] = {
                    "chunk_id": chunk_id,
                    "file_name": file_name,
                    "anchor": anchor,
                    "page_number": (
                        page_number
                        if isinstance(page_number, int)
                        and not isinstance(page_number, bool)
                        else None
                    ),
                    "content_hash": content_hash,
                }
                passages_by_id[chunk_id] = Document(
                    page_content=content,
                    metadata=metadata,
                )
    return list(passages_by_id.values()), tool_error


def _source_id(document: Document) -> str:
    """Return the stable chunk ID for KB passages or transient ref ID for web."""
    metadata = document.metadata
    if metadata.get("source_kind") == "web":
        return str(metadata.get("ref_id") or "")
    return str(metadata.get("chunk_id") or "")


def _web_sources_to_documents(sources: list[dict[str, Any]]) -> list[Document]:
    """Convert verified public web search results into Document objects for grading."""
    documents: list[Document] = []
    for source in sources:
        ref_id = source.get("ref_id")
        source_url = source.get("source_url")
        file_name = source.get("file_name")
        content = source.get("content")
        if (
            isinstance(ref_id, str)
            and ref_id
            and isinstance(source_url, str)
            and source_url
            and isinstance(file_name, str)
            and file_name
            and isinstance(content, str)
            and content.strip()
        ):
            documents.append(
                Document(
                    page_content=content,
                    metadata={
                        "ref_id": ref_id,
                        "source_kind": "web",
                        "chunk_id": None,
                        "source_url": source_url,
                        "file_name": file_name,
                        "anchor": None,
                        "page_number": None,
                        "content_hash": None,
                    },
                )
            )
    return documents


def _try_public_search_fallback(
    state: WorkflowState,
    internal_reason: str,
) -> dict[str, Any] | None:
    """Attempt at most one governed public search when internal evidence is weak."""
    if internal_reason == CONFLICTING_GUIDANCE:
        return None

    from it_support.tools import search_public_web

    cfg = get_config().get("public_search", {})
    if not bool(cfg.get("enabled", False)):
        return None
    if int(cfg.get("max_calls_per_turn", 1)) < 1:
        return None

    web_result = search_public_web(state["question"])
    status = str(web_result.get("status", ""))
    reason_code = str(web_result.get("reason_code", PUBLIC_SEARCH_FAILED))
    if status != "ok":
        return {
            "grade": "ERROR" if status == "error" else "WEAK",
            **fallback_node(
                cast(
                    WorkflowState,
                    _failure(
                        reason_code,
                        status="error" if status == "error" else "limited",
                    ),
                )
            ),
            "reason_code": reason_code,
        }

    web_passages = _web_sources_to_documents(web_result.get("sources", []))
    if not web_passages:
        return {
            "grade": "WEAK",
            **fallback_node(
                cast(
                    WorkflowState,
                    _failure(NO_VERIFIED_PUBLIC_EVIDENCE, status="limited"),
                )
            ),
            "reason_code": NO_VERIFIED_PUBLIC_EVIDENCE,
        }

    web_state: WorkflowState = {
        **state,
        "passages": web_passages,
    }
    return _grade_generate_or_fallback(web_state)


def _grade_generate_or_fallback(
    state: WorkflowState,
    *,
    public_search_state: WorkflowState | None = None,
    refine: Any = None,
) -> dict[str, Any]:
    """Grade evidence, optionally refine once, then answer or fail safely."""
    graded = grade_node(state)
    grounded_state = cast(WorkflowState, {**state, **graded})
    if graded.get("grade") != "GOOD":
        reason_code = str(graded.get("reason_code", INSUFFICIENT_EVIDENCE))
        if (
            callable(refine)
            and graded.get("grade") == "WEAK"
            and reason_code != CONFLICTING_GUIDANCE
        ):
            refined_state = refine(graded)
            if refined_state is not None:
                refined = retrieve_node(refined_state)
                if refined.get("grade") != "ERROR" and refined.get("passages"):
                    return _grade_generate_or_fallback(
                        cast(WorkflowState, {**refined_state, **refined}),
                        public_search_state=refined_state,
                    )
        if (
            public_search_state is not None
            and graded.get("grade") == "WEAK"
            and reason_code != CONFLICTING_GUIDANCE
        ):
            public_result = _try_public_search_fallback(
                public_search_state, reason_code
            )
            if public_result is not None:
                return public_result
        return {
            **graded,
            **fallback_node(grounded_state),
            "passages": state.get("passages", []),
            "reason_code": reason_code,
        }

    generated = generate_node(grounded_state)
    if generated.get("status") != "answered":
        grounded_state = cast(WorkflowState, {**grounded_state, **generated})
        return {
            **graded,
            **generated,
            **fallback_node(grounded_state),
            "passages": state.get("passages", []),
            "reason_code": generated.get("reason_code", ANSWER_GENERATION_FAILED),
        }
    return {
        **graded,
        **generated,
        "passages": state.get("passages", []),
        "action_result": {},
    }


async def operation_node(
    state: WorkflowState, runtime: Runtime[ToolContext]
) -> dict[str, Any]:
    """Run the bounded ReAct agent for adaptive ACTION investigations."""
    route = state.get("route") or "ACTION"
    if route == "ESCALATE":
        return {
            "status": "limited",
            "answer": "I understand that you want human IT assistance. I have not sent a handoff.",
            "reason_code": "escalate",
            "citations": [],
        }

    context = runtime.context or {}
    if (
        not context.get("connection")
        or not context.get("issue_id")
        or not context.get("ticket_id")
    ):
        return {
            "status": "limited",
            "answer": "I need an owned support issue before I can investigate this request safely.",
            "reason_code": "owned_issue_required",
            "citations": [],
        }

    classification = state.get("classification")
    if getattr(classification, "requested_operation", "none") == "mock_unlock":
        if getattr(classification, "target_scope", "unknown") != "self":
            return {
                "status": "limited",
                "answer": "I can only prepare an unlock request for your own synthetic account.",
                "reason_code": "foreign_target",
                "citations": [],
            }
        from it_support.actions import request_registered_action

        action_result = request_registered_action(
            context["connection"],
            employee_id=str(context["employee_id"]),
            issue_id=context["issue_id"],
            ticket_id=context["ticket_id"],
            turn_id=context["turn_id"],
            request_id=str(context["request_id"]),
            proposal_ref="mock_unlock",
            expected_outcome="The employee's synthetic account is unlocked.",
        )
        return {
            "status": "limited",
            "answer": "The account unlock request is ready for independent IT approval.",
            "reason_code": action_result["reason_code"],
            "citations": [],
            "action_result": action_result,
        }

    try:
        mcp_tools: list[Any] = []
        if _explicit_mcp_request(state["question"]):
            from it_support.tools import load_approved_mcp_tools

            try:
                mcp_tools = await load_approved_mcp_tools()
            except Exception as error:  # noqa: BLE001
                logger.warning("MCP discovery failed: %s", type(error).__name__)
        agent = create_troubleshooting_agent(tuple(mcp_tools))
        result = await agent.ainvoke(
            {
                "messages": [
                    {
                        "role": "user",
                        "content": _contextual_question(state),
                    }
                ]
            },
            context=context,
        )
    except Exception as error:  # noqa: BLE001
        logger.warning("Bounded agent failed: %s", type(error).__name__)
        return {
            "grade": "ERROR",
            **fallback_node(cast(WorkflowState, _failure(RETRIEVAL_FAILED))),
            "reason_code": RETRIEVAL_FAILED,
        }

    messages = result.get("messages", [])
    passages, tool_error = _collect_verified_passages(messages)
    if not passages:
        if tool_error:
            return {
                "grade": "ERROR",
                **fallback_node(cast(WorkflowState, _failure(RETRIEVAL_FAILED))),
                "reason_code": RETRIEVAL_FAILED,
            }
        public_result = _try_public_search_fallback(state, NO_VERIFIED_EVIDENCE)
        if public_result is not None:
            return public_result
        return {
            "grade": "WEAK",
            **fallback_node(
                cast(WorkflowState, _failure(NO_VERIFIED_EVIDENCE, status="limited"))
            ),
            "reason_code": NO_VERIFIED_EVIDENCE,
        }

    grounded_state: WorkflowState = {
        **state,
        "passages": passages,
    }
    return _grade_generate_or_fallback(
        grounded_state,
        public_search_state=state,
    )


def knowledge_node(
    state: WorkflowState, runtime: Runtime[ToolContext] | None = None
) -> dict[str, Any]:
    """Retrieve, grade and generate knowledge answers without an agent loop."""
    retrieved = retrieve_node(state)
    if retrieved.get("grade") == "ERROR":
        return {
            **retrieved,
            **fallback_node(cast(WorkflowState, {**state, **retrieved})),
        }

    if not retrieved.get("passages"):
        refined_state = _refined_knowledge_state(
            state, retrieved.get("missing_facts") or state.get("missing_facts", [])
        )
        if refined_state is not None:
            refined = retrieve_node(refined_state)
            if refined.get("grade") == "ERROR":
                retrieved = refined
            elif refined.get("passages"):
                state = refined_state
                retrieved = refined
            else:
                retrieved = refined
        if retrieved.get("passages"):
            return _grade_generate_or_fallback(
                cast(WorkflowState, {**state, **retrieved}),
                public_search_state=state,
            )
        weak_reason = str(retrieved.get("reason_code", NO_VERIFIED_EVIDENCE))
        if weak_reason != CONFLICTING_GUIDANCE:
            public_result = _try_public_search_fallback(state, weak_reason)
            if public_result is not None:
                return public_result
        return {
            **retrieved,
            **fallback_node(cast(WorkflowState, {**state, **retrieved})),
            "reason_code": weak_reason,
        }

    grounded_state = cast(WorkflowState, {**state, **retrieved})
    return _grade_generate_or_fallback(
        grounded_state,
        public_search_state=state,
        refine=lambda graded: _refined_knowledge_state(
            state, graded.get("missing_facts") or state.get("missing_facts", [])
        ),
    )


def _refined_knowledge_state(
    state: WorkflowState, missing_facts: Any
) -> WorkflowState | None:
    """Build one bounded retrieval refinement from safe grader facts."""
    if not isinstance(missing_facts, list):
        return None
    terms = [
        " ".join(str(fact).split())[:120]
        for fact in missing_facts[:3]
        if isinstance(fact, str) and fact.strip()
    ]
    if not terms:
        return None
    refined_question = f"{state['question']} {' '.join(terms)}"
    if refined_question == state["question"]:
        return None
    return cast(WorkflowState, {**state, "question": refined_question})


def _failure(
    reason_code: str,
    *,
    status: str = "error",
    missing_facts: list[str] | None = None,
) -> dict[str, Any]:
    """Build the common safe failure state returned by workflow nodes."""
    return {
        "status": status,
        "reason_code": reason_code,
        "missing_facts": missing_facts or [],
    }


def _verified_documents(documents: list[Document]) -> tuple[list[Document], bool]:
    """Delegate source verification to shared RAG helper."""
    verified, failed = verify_documents(documents)
    if failed:
        logger.warning("Source verification failed")
    return verified, failed


def _format_evidence(documents: list[Document]) -> str:
    """Format verified passages with stable IDs and citation metadata."""
    entries: list[str] = []

    for document in documents:
        metadata = document.metadata
        if metadata.get("source_kind") == "web":
            entries.append(
                f"[{metadata['ref_id']}] PUBLIC WEB — {metadata['file_name']} "
                f"({metadata['source_url']})\n{document.page_content}"
            )
            continue
        location = metadata["anchor"]
        if metadata.get("page_number") is not None:
            location = f"page {metadata['page_number']}, {location}"

        entries.append(
            f"[{metadata['chunk_id']}] {metadata['file_name']} ({location})\n"
            f"{document.page_content}"
        )

    return "\n\n".join(entries)


def _citation(document: Document) -> Citation:
    """Convert verified KB or public web metadata into the typed Citation shape."""
    metadata = document.metadata
    if metadata.get("source_kind") == "web":
        return cast(
            Citation,
            {
                "source_kind": "web",
                "chunk_id": None,
                "source_url": str(metadata["source_url"]),
                "file_name": str(metadata["file_name"]),
                "anchor": None,
                "page_number": None,
                "content_hash": None,
            },
        )
    kb_citation = dict(format_citation(document))
    kb_citation.setdefault("source_kind", "kb")
    kb_citation.setdefault("source_url", None)
    return cast(Citation, kb_citation)


def retrieve_node(state: WorkflowState) -> dict[str, Any]:
    """Retrieve passages and discard content that cannot be independently verified."""
    try:
        documents = search_chunks(_contextual_question(state))
    except Exception as error:  # noqa: BLE001
        return {
            "grade": "ERROR",
            **_failure(RETRIEVAL_FAILED, missing_facts=[type(error).__name__]),
        }

    passages, provider_failure = _verified_documents(documents)
    if provider_failure:
        return {
            "grade": "ERROR",
            **_failure(
                SOURCE_VERIFICATION_FAILED, missing_facts=["source verification"]
            ),
            "passages": [],
        }
    if not passages:
        return {
            "grade": "WEAK",
            **_failure(
                NO_VERIFIED_EVIDENCE,
                status="limited",
                missing_facts=["verified company guidance"],
            ),
            "passages": [],
        }

    return {
        "status": "limited",
        "passages": passages,
        "reason_code": EVIDENCE_RETRIEVED,
    }


def grade_node(state: WorkflowState) -> dict[str, Any]:
    """Grade verified passages and constrain model-selected IDs to retrieved IDs."""
    passages = state.get("passages", [])
    evidence = _format_evidence(passages)

    try:
        grader = get_llm().with_structured_output(
            RelevanceGrade,
            method="json_schema",
            strict=True,
        )
        result = cast(
            RelevanceGrade,
            grader.invoke(
                grading_prompt(
                    state["question"], evidence, state.get("issue_context", "none")
                )
            ),
        )
    except Exception as error:  # noqa: BLE001
        return {
            "grade": "ERROR",
            **_failure(GRADING_FAILED, missing_facts=[type(error).__name__]),
        }

    allowed_ids = {
        _source_id(document) for document in passages if _source_id(document)
    }
    if any(chunk_id not in allowed_ids for chunk_id in result.supporting_ids):
        return {
            "grade": "ERROR",
            **_failure(INVALID_SUPPORTING_IDS, missing_facts=["verified chunk IDs"]),
        }
    supporting_ids = list(dict.fromkeys(result.supporting_ids))

    if result.conflicting:
        grade = "WEAK"
        reason_code = CONFLICTING_GUIDANCE
    elif result.grade == "GOOD" and supporting_ids:
        grade = "GOOD"
        reason_code = EVIDENCE_RETRIEVED
    else:
        grade = "WEAK"
        reason_code = INSUFFICIENT_EVIDENCE

    return {
        "grade": grade,
        "supporting_ids": supporting_ids,
        "missing_facts": result.missing_facts,
        "reason_code": reason_code,
    }


def generate_node(state: WorkflowState) -> dict[str, Any]:
    """Generate an answer and expose only citations validated against evidence."""
    supporting_ids = set(state.get("supporting_ids", []))
    passages = [
        document
        for document in state.get("passages", [])
        if _source_id(document) in supporting_ids
    ]

    if not passages:
        return _failure(NO_SUPPORTING_EVIDENCE, status="limited")

    try:
        generator = get_llm().with_structured_output(
            GroundedAnswer,
            method="json_schema",
            strict=True,
        )
        result = cast(
            GroundedAnswer,
            generator.invoke(
                answer_prompt(
                    state["question"],
                    _format_evidence(passages),
                    state.get("issue_context", "none"),
                )
            ),
        )
    except Exception as error:  # noqa: BLE001
        return _failure(
            ANSWER_GENERATION_FAILED,
            missing_facts=[type(error).__name__],
        )

    citation_ids = list(dict.fromkeys(result.cited_chunk_ids))
    if any(chunk_id not in supporting_ids for chunk_id in citation_ids):
        return _failure(INVALID_CITATION_IDS, status="limited")
    if not result.answer.strip() or not citation_ids:
        return _failure(UNCITED_ANSWER, status="limited")

    citations = [
        _citation(document)
        for document in passages
        if _source_id(document) in citation_ids
    ]
    return {
        "status": "answered",
        "answer": result.answer.strip(),
        "citations": citations,
        "reason_code": GROUNDED_ANSWER,
    }


def fallback_node(state: WorkflowState) -> dict[str, Any]:
    """Return a safe limitation when evidence is missing, conflicting or unavailable."""
    reason_code = state.get("reason_code", "insufficient_evidence")
    if reason_code == CONFLICTING_GUIDANCE:
        answer = "The available company guidance is conflicting, so I cannot give a reliable instruction. Please contact IT."
    elif reason_code == PUBLIC_SEARCH_FAILED:
        answer = "I could not find verified company guidance, and public search failed right now. Please try again or contact IT."
    elif reason_code == PUBLIC_SEARCH_UNCONFIGURED:
        answer = "I could not find verified company guidance, and public search is not configured. Please provide more details or contact IT."
    elif reason_code == PUBLIC_QUERY_REJECTED:
        answer = "I could not find verified company guidance, and this question cannot be sent safely to public search. Please contact IT."
    elif reason_code == MCP_UNAVAILABLE:
        answer = "The requested support capability is unavailable. Please contact IT."
    elif reason_code == NO_VERIFIED_PUBLIC_EVIDENCE:
        answer = "I could not find verified company or public guidance for this question. Please provide more details or contact IT."
    elif reason_code in {
        RETRIEVAL_FAILED,
        GRADING_FAILED,
        ANSWER_GENERATION_FAILED,
        SOURCE_VERIFICATION_FAILED,
    }:
        answer = "I could not verify the company guidance right now. Please try again or contact IT."
    else:
        answer = "I could not find verified company guidance for this question. Please provide more details or contact IT."

    return {
        "status": "error" if reason_code.endswith("failed") else "limited",
        "answer": answer,
        "citations": [],
    }
