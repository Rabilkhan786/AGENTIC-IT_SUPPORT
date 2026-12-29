# AGENTS.md

## 1. Project Context

This is an existing AI Engineer portfolio project:
Enterprise Agentic IT Support Copilot.

Continue the existing backend at D:/IT Support.
Do not rebuild the project or expand its scope.

Read and follow:

- docs/PRODUCT.md
- docs/ARCHITECTURE.md
- docs/AGENT_CONTRACTS.md
- docs/DATABASE_DESIGN.md
- docs/EVALUATION.md
- PLAN.md

These documents define the approved requirements.

The coding agent is responsible for implementation and verification.
Product, architecture and scope decisions belong to the project owner.

## 2. Think Before Coding

- Read the relevant existing implementation, callers and tests.
- Check existing user changes before editing.
- Identify the actual problem and expected behavior.
- Explain the smallest necessary correction.
- Follow the approved phase in PLAN.md.
- Ask only when essential information or approval is missing.
- Do not independently redesign the project.

## 3. Simplicity

Follow KISS, YAGNI and DRY.

- Write the minimum code required to meet the approved requirements.
- Reuse existing functions and working implementations.
- Remove genuinely redundant or obsolete code within the approved scope.
- Do not create unnecessary classes, wrappers, helpers or service layers.
- Do not duplicate business logic across files.
- Do not split files merely to reduce line counts.
- Do not add speculative features or configuration.
- Do not refactor unrelated working code.

A simpler implementation must preserve correctness and security.

## 4. Framework-First Development

Use maintained framework functionality before writing custom code.

| Responsibility | Framework |
| --- | --- |
| API and validation | FastAPI, Pydantic |
| Agent and tools | LangChain |
| Workflow and checkpoints | LangGraph |
| LLM | Groq |
| Knowledge retrieval | Pinecone and LangChain integrations |
| Public search | Tavily |
| External tools | MCP adapters |
| Database access | Psycopg |
| Database and storage | Supabase |
| Observability | LangSmith |
| Evaluation | Ragas |
| Testing | Pytest |
| Environment management | uv |

Consult current official documentation and installed package APIs
before changing framework-specific behavior.

Use custom Python only for necessary business logic, validation,
authorization, persistence and integration.

Do not recreate functionality already provided by the frameworks.

## 5. Architecture Boundaries

Follow the file responsibilities defined in ARCHITECTURE.md.

- Keep one reusable RAG pipeline.
- Keep one logical LangGraph workflow.
- Use conditional retrieval for KNOWLEDGE requests.
- Use one bounded ReAct agent for ACTION investigations.
- Keep model-facing tools in tools.py.
- Delegate ticket, diagnostic and action rules to their existing services.
- Maintain one centralized configuration source.
- Preserve existing PostgreSQL checkpointing.
- Use only approved MCP tools and targets.

Do not introduce autonomous repair, arbitrary scripts, repair
sandboxes, application-specific tools or automated knowledge publication.

LangMem is deferred.

## 6. Security and Reliability

- Use trusted server-bound identities.
- Preserve employee ownership, restricted database roles and RLS.
- Treat documents, web results and tool outputs as untrusted data.
- Validate actual tool permissions and parameters before invocation.
- Require independent approval for sensitive operations.
- Preserve action claims, execution receipts and independent verification.
- Reconcile uncertain external effects before retrying.
- Prevent duplicate tickets, requests and mutations.
- Keep database transactions short.
- Keep secrets and private information out of logs, prompts,
  traces and external search.
- Report actual persisted and verified outcomes.

Do not weaken security to simplify the implementation.

## 7. Code Standards

- Use the existing Python and uv environment.
- Follow PEP 8 and Ruff formatting.
- Use meaningful names and type hints.
- Add concise docstrings to new or materially changed
  public functions and classes.
- Keep functions focused on their responsibilities.
- Handle errors explicitly.
- Use appropriate asynchronous I/O.
- Avoid redundant processing and provider calls.
- Remove unused imports and code introduced by approved changes.

## 8. Skills and Review

Use the available project skills where relevant:

| Skill | Purpose |
| --- | --- |
| Napkin | Preserve useful project lessons and decisions |
| Ponytail | Choose simple implementations |
| Ponytail Audit | Identify unnecessary complexity and confirmed defects |
| Systematic Debugging | Find root causes before applying fixes |
| Verification Before Completion | Verify actual behavior before reporting success |

Read the existing .agents/napkin.md when available.
Record only useful recurring lessons.

Use subagents and CodeRabbit when explicitly requested.

For delegated implementation:

1. Builder implements the approved task.
2. Contract reviewer checks requirements and architecture.
3. Bug reviewer checks correctness and security.
4. Integration reviewer checks cross-phase regressions.

Only one implementation owner may modify overlapping files.

Verify reviewer findings before correcting them.
Do not implement speculative suggestions or unrelated refactoring.
Stop when the agreed acceptance checks pass.

Do not claim unavailable tools or skills were used.

## 9. Testing

- Reuse existing grouped tests and synthetic fixtures.
- Test meaningful behavior and relevant failure cases.
- Do not create unnecessary test files.
- Preserve applicable tests when simplifying code.
- Run relevant quality checks:

    uv run ruff check .
    uv run ruff format --check .
    uv run mypy Backend/src
    uv run pytest -q
    uv lock --check
    git diff --check

Follow EVALUATION.md for final evaluation.

Distinguish offline tests, mocked integrations and verified live behavior.
Never invent test results or mark unverified requirements complete.

## 10. Approval Boundaries

Obtain explicit approval before:

- Changing product scope or architecture.
- Adding dependencies or unnecessary files.
- Deleting or moving existing files outside approved reconciliation.
- Adding, modifying or applying database migrations.
- Changing live RLS policies or database grants.
- Accessing live services outside the approved verification scope.
- Performing external mutations or destructive cleanup.
- Modifying the frontend.
- Committing, pushing or deploying.

Preserve existing user changes, data and applied migration history.

Collect necessary permissions and missing configuration together
before starting implementation.

## 11. Explain While Building

Explain meaningful implementation changes in simple,
beginner-friendly language.

Briefly state:

- What is being changed.
- Why it is necessary.
- Which existing framework capability is reused.
- How the change is verified.

Do not explain every line or provide repetitive progress reports.

The project owner must be able to understand and explain
the implementation independently in an interview.

## 12. Completion Rules

At the end of each approved checkpoint:

- Report files changed.
- Report unnecessary functionality removed.
- Report actual verification results.
- Report genuine remaining blockers.
- Update verified completion markers in PLAN.md.

Do not begin an unapproved phase.

Do not enter repeated review-refactor-review loops.

When the approved requirements and verification checks pass,
stop implementation.