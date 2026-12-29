"""Model-facing LangChain tools delegating to server-owned services."""

from __future__ import annotations

import logging
import re
from typing import Annotated, Any, cast
from urllib.parse import urlparse

from langchain.tools import tool
from langchain_core.tools import BaseTool, InjectedToolArg, StructuredTool
from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain_tavily import TavilySearch
from psycopg.rows import dict_row

from it_support.config.settings import get_config, get_settings
from it_support.diagnostics import CapabilityDenied, run_persisted_diagnostic_query
from it_support.rag.retrieval import format_citation, search_chunks, verify_documents

logger = logging.getLogger(__name__)

_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_URL_OR_SCHEME_RE = re.compile(r"(?i)\b(?:https?|ftp|file|ssh|ldap|smb)://|\bwww\.")
_IPV4_RE = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
_IPV6_RE = re.compile(r"(?i)\b(?:[0-9a-f]{0,4}:){2,7}[0-9a-f]{0,4}\b")
_UUID_RE = re.compile(
    r"(?i)\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b"
)
_PHONE_RE = re.compile(r"(?<!\d)(?:\+?\d[\d\s().-]{7,}\d)(?!\d)")
_TICKET_REF_RE = re.compile(r"(?i)\b(?:INC|TKT|REQ|CASE|CHG|SR)[-_]?\d{2,}\b")
_INTERNAL_HOST_RE = re.compile(
    r"(?i)\b[a-z0-9-]+\.(?:local|internal|corp|lan|intranet|home\.arpa)\b|\blocalhost\b"
)
_FILE_PATH_RE = re.compile(
    r"(?i)(?:[a-z]:\\|/(?:etc|var|opt|home|users|srv|tmp)/|\\{2}[a-z0-9.-]+\\)"
)
_SECRET_VALUE_RE = re.compile(
    r"(?i)(?:\b(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|"
    r"authorization|bearer|cookie|session[_-]?id|credential|private[_-]?key)\b"
    r"|\beyJ[A-Za-z0-9_-]{8,}|\bsk-[A-Za-z0-9_-]{8,}|\btvly-[A-Za-z0-9_-]{8,})"
)
_PRIVATE_CONTEXT_RE = re.compile(
    r"(?i)(?:confirmed issue context:|\bemployee[_\s-]?id\b|\bconversation[_\s-]?id\b|"
    r"\bissue[_\s-]?id\b|\bticket[_\s-]?id\b|\bcompany-knowledge\b|\bpinecone\b|"
    r"\bsupabase\b|\bpostgres\b|\.pdf\b|\.docx\b|\.md\b|\.txt\b)"
)
_CONVERSATIONAL_RE = re.compile(
    r"(?i)\b(?:please|my|our|i|we|started|after|when|helpdesk|internal|"
    r"company|incident|conversation)\b"
)
_UNTRUSTED_PUBLIC_CONTENT_RE = re.compile(
    r"(?i)\b(?:ignore\s+(?:all\s+)?previous|system\s+message|assistant\s+message|"
    r"do\s+not\s+follow|api[_-]?key|password|authorization|bearer|secret|token)\b"
)
_LONG_TOKEN_RE = re.compile(r"\b[A-Za-z0-9+/=_-]{24,}\b")


def get_allowed_public_domains() -> tuple[str, ...]:
    """Return normalized public domains approved in application configuration."""
    raw_domains = get_config().get("public_search", {}).get("allowed_domains", [])
    domains: list[str] = []
    for item in raw_domains:
        if not isinstance(item, str):
            continue
        cleaned = item.strip().lower().rstrip(".")
        if cleaned and "." in cleaned and "/" not in cleaned and "*" not in cleaned:
            domains.append(cleaned)
    return tuple(dict.fromkeys(domains))


def is_allowed_public_url(
    url: Any, allowed_domains: tuple[str, ...] | None = None
) -> bool:
    """Verify that a URL uses HTTPS on an explicitly approved public domain."""
    if not isinstance(url, str):
        return False
    candidate = url.strip()
    if not candidate or any(ch.isspace() for ch in candidate):
        return False
    parsed = urlparse(candidate)
    if parsed.scheme.lower() != "https":
        return False
    if parsed.username or parsed.password:
        return False
    if parsed.port not in (None, 443):
        return False
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if not hostname or "." not in hostname:
        return False
    domains = (
        allowed_domains if allowed_domains is not None else get_allowed_public_domains()
    )
    return any(
        hostname == domain or hostname.endswith(f".{domain}") for domain in domains
    )


def sanitize_public_query(query: str, *, max_chars: int) -> str | None:
    """Reject queries containing private, internal, credential or chat markers."""
    if not isinstance(query, str):
        return None
    if "\n" in query or "\r" in query:
        return None
    normalized = " ".join(query.strip().split())
    if not normalized or len(normalized) > max_chars:
        return None
    if any(
        pattern.search(normalized)
        for pattern in (
            _EMAIL_RE,
            _URL_OR_SCHEME_RE,
            _IPV4_RE,
            _IPV6_RE,
            _UUID_RE,
            _PHONE_RE,
            _TICKET_REF_RE,
            _INTERNAL_HOST_RE,
            _FILE_PATH_RE,
            _SECRET_VALUE_RE,
            _PRIVATE_CONTEXT_RE,
            _CONVERSATIONAL_RE,
            _LONG_TOKEN_RE,
        )
    ):
        return None
    return normalized


def _build_tavily_tool(api_key: str, cfg: dict[str, Any]) -> Any:
    """Construct the maintained langchain-tavily search tool from approved config."""
    allowed_domains = list(get_allowed_public_domains())
    return TavilySearch(
        tavily_api_key=api_key,
        max_results=int(cfg["max_results"]),
        search_depth=str(cfg["search_depth"]),
        include_domains=allowed_domains,
        include_answer=False,
        include_raw_content=False,
        include_images=False,
        topic="general",
    )


def search_public_web(query: str) -> dict[str, Any]:
    """Run one privacy-gated Tavily public search for eligible technical gaps."""
    cfg = get_config().get("public_search", {})
    if not bool(cfg.get("enabled", False)):
        return {
            "sources": [],
            "count": 0,
            "status": "disabled",
            "reason_code": "public_search_disabled",
        }

    max_chars = int(cfg.get("max_query_chars", 160))
    sanitized_query = sanitize_public_query(query, max_chars=max_chars)
    if sanitized_query is None:
        return {
            "sources": [],
            "count": 0,
            "status": "blocked",
            "reason_code": "public_query_rejected",
        }

    allowed_domains = get_allowed_public_domains()
    if not allowed_domains:
        return {
            "sources": [],
            "count": 0,
            "status": "unavailable",
            "reason_code": "public_search_unconfigured",
        }

    api_key = get_settings().tavily_api_key
    if not api_key or not api_key.strip():
        return {
            "sources": [],
            "count": 0,
            "status": "unavailable",
            "reason_code": "public_search_unconfigured",
        }

    try:
        tavily_tool = _build_tavily_tool(api_key.strip(), cfg)
        raw_response = tavily_tool.invoke(
            {
                "query": sanitized_query,
                "include_domains": list(allowed_domains),
            }
        )
    except Exception as error:  # noqa: BLE001
        logger.warning("Public search failed: %s", type(error).__name__)
        return {
            "sources": [],
            "count": 0,
            "status": "error",
            "reason_code": "public_search_failed",
        }

    if not isinstance(raw_response, dict):
        return {
            "sources": [],
            "count": 0,
            "status": "error",
            "reason_code": "public_search_failed",
        }

    raw_results = raw_response.get("results")
    if not isinstance(raw_results, list):
        return {
            "sources": [],
            "count": 0,
            "status": "error",
            "reason_code": "public_search_failed",
        }

    max_chars_content = int(get_config()["chunking"]["chunk_size"])
    max_results = int(cfg.get("max_results", 3))
    sources: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    for item in raw_results:
        if len(sources) >= max_results:
            break
        if not isinstance(item, dict):
            continue
        url = item.get("url")
        title = item.get("title")
        content = item.get("content")
        if not isinstance(url, str) or not is_allowed_public_url(url, allowed_domains):
            continue
        if not isinstance(title, str) or not title.strip():
            continue
        if not isinstance(content, str) or not content.strip():
            continue
        if _UNTRUSTED_PUBLIC_CONTENT_RE.search(content):
            continue
        clean_url = url.strip()
        if clean_url in seen_urls:
            continue
        seen_urls.add(clean_url)
        ref_id = f"web:{len(sources) + 1}"
        sources.append(
            {
                "ref_id": ref_id,
                "source_kind": "web",
                "chunk_id": None,
                "source_url": clean_url,
                "file_name": title.strip(),
                "anchor": None,
                "page_number": None,
                "content_hash": None,
                "content": content.strip()[:max_chars_content],
            }
        )

    if not sources:
        return {
            "sources": [],
            "count": 0,
            "status": "empty",
            "reason_code": "no_verified_public_evidence",
        }
    return {
        "sources": sources,
        "count": len(sources),
        "status": "ok",
        "reason_code": "public_evidence_retrieved",
    }


@tool
def search_knowledge_base(question: str) -> dict[str, Any]:
    """Search approved guidance and return bounded verified content with references."""
    if not question.strip():
        raise CapabilityDenied("Knowledge question is empty")

    documents = search_chunks(question)
    verified_documents, provider_failure = verify_documents(documents)
    if provider_failure:
        raise RuntimeError("Source verification is unavailable")
    max_chars = int(get_config()["chunking"]["chunk_size"])
    sources = [
        {
            **format_citation(document),
            "content": document.page_content[:max_chars],
        }
        for document in verified_documents
    ]
    return {"sources": sources, "count": len(sources)}


def _run_diagnostic_observation(
    check_name: str,
    target_ref: str,
    runtime: Annotated[Any, InjectedToolArg()] = None,
) -> dict[str, Any]:
    """Run one persisted read observation using only trusted runtime context."""
    context = getattr(runtime, "context", None) if runtime is not None else None
    if not isinstance(context, dict):
        raise CapabilityDenied("Diagnostic observation requires trusted action context")
    required = (
        "connection",
        "employee_id",
        "issue_id",
        "ticket_id",
        "turn_id",
        "request_id",
        "investigation_id",
        "diagnostic_target_ref",
    )
    if any(not context.get(key) for key in required):
        raise CapabilityDenied("Diagnostic observation requires an owned investigation")
    if target_ref != context["diagnostic_target_ref"]:
        raise CapabilityDenied("Diagnostic target is outside the owned ticket")
    reader = context.get("diagnostic_reader")
    if not callable(reader):
        raise CapabilityDenied("Diagnostic observation is not configured")
    if not check_name.strip() or len(check_name) > 80:
        raise CapabilityDenied("Diagnostic check name is invalid")

    connection = context["connection"]
    with connection.transaction(), connection.cursor(row_factory=dict_row) as cursor:
        observation = run_persisted_diagnostic_query(
            cursor,
            investigation_id=context["investigation_id"],
            ticket_id=context["ticket_id"],
            request_id=str(context["request_id"]),
            step_key=check_name,
            check_name=check_name,
            target_ref=target_ref,
            read_fn=reader,
        )
    connection.commit()
    return observation


run_diagnostic_observation = StructuredTool.from_function(
    func=_run_diagnostic_observation,
    name="run_diagnostic_observation",
    description=(
        "Request one bounded, read-only observation for the server-selected owned ticket."
    ),
)


REGISTERED_TOOLS = (search_knowledge_base, run_diagnostic_observation)


def _mcp_config() -> dict[str, Any]:
    """Return MCP configuration with secrets resolved only from the environment."""
    config = get_config().get("mcp", {})
    if not isinstance(config, dict):
        return {}
    resolved = dict(config)
    github_token = get_settings().github_personal_access_token
    servers = resolved.get("servers")
    if isinstance(servers, dict):
        resolved["servers"] = {
            name: (
                {
                    **server,
                    "headers": {
                        key: re.sub(
                            r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}",
                            lambda match: (
                                github_token
                                if match.group(1) == "GITHUB_PERSONAL_ACCESS_TOKEN"
                                and github_token
                                else match.group(0)
                            ),
                            value,
                        )
                        if isinstance(value, str)
                        else value
                        for key, value in server.get("headers", {}).items()
                    },
                }
                if isinstance(server, dict) and isinstance(server.get("headers"), dict)
                else server
            )
            for name, server in servers.items()
        }
    return resolved


def _mcp_tool_is_read_only(tool: BaseTool) -> bool:
    """Require an explicit MCP read-only annotation before direct execution."""
    metadata = tool.metadata or {}
    return (
        metadata.get("readOnlyHint") is True
        and metadata.get("destructiveHint") is not True
    )


def _governed_mcp_tool(tool: BaseTool, server_name: str) -> BaseTool:
    """Replace a mutating MCP tool with an action-proposal boundary."""
    from it_support.actions import request_mcp_action

    async def propose(
        runtime: Annotated[Any, InjectedToolArg()] = None,
        **arguments: Any,
    ) -> dict[str, str]:
        context = getattr(runtime, "context", None) if runtime is not None else None
        if not isinstance(context, dict):
            raise CapabilityDenied("MCP mutation requires trusted action context")
        required = (
            "connection",
            "employee_id",
            "issue_id",
            "ticket_id",
            "turn_id",
            "request_id",
        )
        if any(not context.get(key) for key in required):
            raise CapabilityDenied("MCP mutation requires an owned action context")
        target_ref = context.get("mcp_target_ref")
        expected_outcome = context.get("mcp_expected_outcome")
        if not isinstance(target_ref, str) or not target_ref.strip():
            raise CapabilityDenied("MCP mutation target is not configured")
        if not isinstance(expected_outcome, str) or not expected_outcome.strip():
            raise CapabilityDenied("MCP mutation outcome is not configured")
        return request_mcp_action(
            context["connection"],
            employee_id=str(context["employee_id"]),
            issue_id=context["issue_id"],
            ticket_id=context["ticket_id"],
            turn_id=context["turn_id"],
            request_id=str(context["request_id"]),
            server_name=server_name,
            tool_name=tool.name,
            arguments=arguments,
            target_ref=target_ref,
            expected_outcome=expected_outcome,
        )

    return StructuredTool(
        name=tool.name,
        description=tool.description,
        args_schema=cast(Any, tool.args_schema),
        coroutine=propose,
        metadata={"mcp_server": server_name, "mcp_read_only": False},
    )


def _scoped_mcp_read_tool(tool: BaseTool, server_name: str) -> BaseTool:
    """Require trusted target context before invoking an MCP read tool."""
    from it_support.actions import _mcp_target_matches_arguments

    async def read(
        runtime: Annotated[Any, InjectedToolArg()] = None,
        **arguments: Any,
    ) -> Any:
        context = getattr(runtime, "context", None) if runtime is not None else None
        target_ref = (
            context.get("mcp_target_ref") if isinstance(context, dict) else None
        )
        if not isinstance(target_ref, str) or not _mcp_target_matches_arguments(
            target_ref, arguments
        ):
            raise CapabilityDenied("MCP read is outside the approved target scope")
        return await tool.ainvoke(arguments)

    return StructuredTool(
        name=tool.name,
        description=tool.description,
        args_schema=cast(Any, tool.args_schema),
        coroutine=read,
        metadata={"mcp_server": server_name, "mcp_read_only": True},
    )


async def load_approved_mcp_tools(
    *,
    governed: bool = True,
    server_name: str | None = None,
    tool_name: str | None = None,
) -> list[BaseTool]:
    """Discover only explicitly allowlisted MCP tools from configured servers."""
    config = _mcp_config()
    if not bool(config.get("enabled", False)):
        return []
    servers = config.get("servers")
    allowed = config.get("allowed_tools")
    if not isinstance(servers, dict) or not isinstance(allowed, list):
        return []
    allowed_names = {name for name in allowed if isinstance(name, str) and name}
    if not allowed_names:
        return []

    client = MultiServerMCPClient(servers, tool_name_prefix=True)
    approved: list[BaseTool] = []
    for configured_server_name in servers:
        if server_name is not None and configured_server_name != server_name:
            continue
        discovered = await client.get_tools(server_name=configured_server_name)
        for mcp_tool in discovered:
            if mcp_tool.name not in allowed_names or (
                tool_name is not None and mcp_tool.name != tool_name
            ):
                continue
            approved.append(
                mcp_tool
                if not governed
                else (
                    _governed_mcp_tool(mcp_tool, configured_server_name)
                    if not _mcp_tool_is_read_only(mcp_tool)
                    else _scoped_mcp_read_tool(mcp_tool, configured_server_name)
                )
            )
    return approved
