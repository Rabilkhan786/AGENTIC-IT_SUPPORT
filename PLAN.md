# Enterprise Agentic IT Support Copilot — Implementation Plan

## 1. Project Status

Continue the existing backend at D:/IT Support.

Preserve previously completed functionality and implement only
the revised scope defined in PRODUCT.md.

| Phase | Deliverable | Status |
| --- | --- | --- |
| 1 | Backend foundation | Previously completed |
| 2 | Employee identity and access | Previously completed |
| 3 | Conversations and messages | Previously completed |
| 4 | Knowledge ingestion and hybrid retrieval | Previously completed |
| 5 | Grounded answers and citations | Previously completed |
| 6 | FastAPI integration | Previously completed |
| 7 | Routing and issue memory | Previously completed |
| 8 | Tickets and human handoff | Previously completed |
| 9 | Agentic RAG and MCP integration | Reconciliation required |
| 10 | Knowledge maintenance | Scope correction required |
| 11 | Governed Tavily search | Implemented; regression verification required |
| 12 | Evaluation dataset and regression tests | Pending |
| 13 | Observability | Pending |
| 14 | Integration and security verification | Pending |
| 15 | Performance and quality evaluation | Pending |
| 16 | Portfolio completion | Pending |

## 2. Implementation Rules

- Follow PRODUCT.md, ARCHITECTURE.md, AGENT_CONTRACTS.md,
  DATABASE_DESIGN.md, EVALUATION.md and AGENTS.md.
- Reuse existing framework functionality and working code.
- Do not expand the approved scope.
- Preserve existing data, security controls and migration history.
- Obtain approval before changing dependencies, database schemas
  or external resources.
- Mark tasks complete only after verification.

## 3. Completed Foundation

### Phase 1 — Backend Foundation

- [x] Python project and uv environment.
- [x] FastAPI application.
- [x] Centralized configuration.
- [x] Ruff and Mypy configuration.

### Phase 2 — Employee Identity and Access

- [x] Synthetic employee identities.
- [x] Restricted PostgreSQL access.
- [x] Employee ownership and RLS.

### Phase 3 — Conversations and Messages

- [x] Conversation and message persistence.
- [x] Issue context storage.
- [x] Request deduplication and replay.

### Phase 4 — Knowledge Ingestion and Hybrid Retrieval

- [x] PDF, DOCX, Markdown and TXT ingestion.
- [x] Supabase Storage integration.
- [x] Dense and sparse Pinecone indexes.
- [x] Hybrid retrieval and reranking.

### Phase 5 — Grounded Answers and Citations

- [x] Evidence grading.
- [x] Grounded answer generation.
- [x] Verified source citations.

### Phase 6 — FastAPI Integration

- [x] Conversation endpoints.
- [x] Message submission and response persistence.
- [x] Citation retrieval.

### Phase 7 — Routing and Issue Memory

- [x] Five-route LangGraph workflow.
- [x] Issue selection and context recovery.
- [x] Confirmed facts and troubleshooting attempts.
- [x] PostgreSQL checkpointing.

### Phase 8 — Tickets and Human Handoff

- [x] Ticket creation and reuse.
- [x] Ticket lifecycle and event history.
- [x] Resolution confirmation and recurrence.
- [x] Human handoff.

These completion markers represent historical implementation.
Final regression verification remains part of Phase 14.

## 4. Implementation Reconciliation

### Phase 9 — Agentic RAG and MCP Integration

#### 9A — Backend Simplification

- [ ] Reconcile Phases 1–9 against the revised project requirements.
- [x] Remove obsolete device repair and sandbox code if any remains.
- [x] Remove active device inventory management dependencies.
- [x] Retire unused generic audit event functionality.
- [x] Remove duplicated business logic and unnecessary wrappers.
- [x] Simplify conversations.py, tickets.py, actions.py,
      diagnostics.py, tools.py and workflow/nodes.py.
- [x] Preserve ownership, persistence, ticket lifecycle and recovery.
- [x] Verify the existing synthetic account unlock workflow.

#### 9B — Agentic RAG

- [x] Verify conditional KNOWLEDGE retrieval, grading and generation.
- [x] Retain bounded query refinement.
- [x] Restrict ReAct to ACTION investigations.
- [ ] Consolidate shared evidence processing.
- [x] Verify context-aware troubleshooting and safe fallback.
- [x] Eliminate unnecessary model and retrieval calls.

#### 9C — MCP Integration

- [x] Select one approved external MCP service and test resource.
- [x] Configure authorized tools, credentials and permitted targets.
- [x] Use maintained MCP adapters for tool registration.
- [x] Verify authorized read operations where supported.
- [x] Integrate controlled mutations with the existing action service.
- [x] Verify independent approval, execution receipts and outcome checks.
- [x] Demonstrate one real controlled external operation.

### Phase 10 — Knowledge Maintenance

- [x] Preserve manual document ingestion, replacement and withdrawal.
- [x] Preserve existing publication.json source eligibility checks.
- [x] Remove automated resolution draft and knowledge review functionality.
- [x] Remove publication.py after confirming its callers are retired.
- [x] Remove publisher connection and credential requirements.
- [x] Retire resolution_drafts and publication_reviews from active use.
- [x] Review and reconcile the unapplied corrective migration so
      existing publication records cannot be accessed improperly.
- [ ] Target the approved 17-table active application schema.
- [x] Verify existing knowledge sources remain eligible and accessible.
- [x] Verify replacement, withdrawal and citation integrity.

Preserve existing records and applied migrations.
Do not physically delete retired tables as part of this phase.

### Phase 11 — Governed Tavily Search

- [x] Verify company-first knowledge retrieval.
- [x] Verify eligible public search fallback.
- [x] Verify query sanitization and domain allowlisting.
- [x] Enforce one public search per turn.
- [x] Verify public evidence and citations.
- [x] Verify provider failure handling.
- [x] Confirm Tavily integration works with an approved live query.

### Implementation Completion Gate

- [ ] Revised architecture and source code are aligned.
- [ ] Obsolete functionality is removed from active use.
- [ ] All required integrations are functional.
- [ ] Existing data and essential security controls are preserved.
- [ ] Ruff, formatting, Mypy and regression tests pass.

Complete this gate before progressing to Phase 12.

## 5. Evaluation and Verification

### Phase 12 — Evaluation Dataset and Regression Tests

- [x] Reuse existing Pytest tests and synthetic fixtures.
- [x] Prepare the 100 core regression scenarios.
- [x] Prepare the 20 workflow regression scenarios.
- [x] Freeze a separate held-out evaluation dataset.
- [x] Label expected routes, relevant evidence and outcomes.
- [x] Configure Ragas evaluation.
- [ ] Execute controlled regression cases.

The runner executed the validated reference subset and checkpointed results;
the remaining rows require separate behavioral fixtures.

Follow the coverage defined in EVALUATION.md.
Do not create one Python test file per scenario.

### Phase 13 — Observability

- [x] Configure LangSmith.
- [ ] Trace workflow, model, retrieval and tool execution.
- [ ] Record latency, token usage and provider cost.
- [ ] Exclude credentials and private content from traces.
- [ ] Verify telemetry failure does not interrupt safe support.

The configured personal LangSmith key currently receives HTTP 403 for the
named project; project/workspace authorization is still required.

### Phase 14 — Integration and Security Verification

- [ ] Verify Phases 1–11 through end-to-end regression checks.
- [ ] Verify employee ownership and PostgreSQL RLS.
- [ ] Verify conversation memory and ticket lifecycle.
- [ ] Verify company retrieval and citation accuracy.
- [ ] Verify governed public search.
- [ ] Verify controlled mock account unlock.
- [x] Verify real authorized MCP operation.
- [ ] Verify approval denial, expiry and cancellation.
- [ ] Verify duplicate request and execution prevention.
- [ ] Verify restart recovery and uncertain outcome handling.
- [ ] Verify prompt injection and private data protection.
- [x] Correct confirmed defects.

### Phase 15 — Performance and Quality Evaluation

- [ ] Evaluate basic RAG against Agentic RAG.
- [x] Compare dense, sparse, hybrid and reranked retrieval.
- [x] Measure Recall@5 and MRR.
- [ ] Measure faithfulness, answer relevancy and context precision.
- [ ] Measure routing, citation and tool selection accuracy.
- [x] Measure P50 and P95 response latency.
- [x] Record token usage; provider cost remains unavailable.
- [ ] Execute held-out evaluations.
- [ ] Report failures and optimize measured bottlenecks.
- [ ] Publish actual evaluation results and limitations.

The report contains actual partial Basic/Agentic, retrieval, latency and token
results. Ragas remains open because the replacement key authenticated, but
judge calls were rate-limited or incomplete and produced no valid aggregate.
Only eight knowledge cases have verified references; blocked and behavioral
cases are not counted as numeric RAG results.

Use evaluation evidence to justify improvements.
Do not introduce additional product features.

## 6. Portfolio Completion

### Phase 16 — Package and Demonstrate

- [x] Prepare README.md.
- [ ] Include architecture and workflow diagrams.
- [x] Document installation and configuration.
- [x] Provide reproducible backend usage instructions.
- [ ] Demonstrate grounded company knowledge answers.
- [ ] Demonstrate context-aware troubleshooting.
- [ ] Demonstrate ticket creation, reuse and closure.
- [ ] Demonstrate controlled approval and external execution.
- [ ] Demonstrate unresolved issue handoff.
- [x] Include evaluation and performance results.
- [x] Document limitations.
- [ ] Run final quality and regression checks.
- [ ] Prepare the repository for portfolio publication.

## 7. Final Completion Criteria

- [ ] All approved product requirements are implemented.
- [ ] No retired functionality remains active.
- [ ] One real MCP integration is independently verified.
- [ ] Required safety tests pass without observed violations.
- [ ] Evaluation results are reproducible.
- [ ] Backend setup and demonstration are documented.
- [ ] Project is ready for portfolio presentation.

Stop after completion. Additional features require separate approval.
