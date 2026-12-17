# Enterprise Autonomous IT Support & Remediation Agent — Architecture

**Owner** Rabil · **For review** · `docs/ARCHITECTURE.md`

**Scope** Python backend and AI evaluation for one fictional company using synthetic data

This is the primary technical reference. `PRODUCT.md` defines user outcomes,
`AGENT_CONTRACTS.md` defines graph behavior, `DATABASE_DESIGN.md` defines
persistence, and `EVALUATION.md` defines evidence and comparison rules.

## 1. Implementation boundaries

Build one LangGraph assistant behind FastAPI. Its first result to demonstrate is an answer to a VPN question that cites an approved active passage in a company guide. A Python client must be able to reproduce this result without a frontend.

### Instructions for coding agents

1. Read `AGENTS.md` and the current task in `PLAN.md` at the repository root. Check the requirement in [PRODUCT.md](PRODUCT.md) before editing code.
2. Use section 12 to find the responsible module. Keep existing code that satisfies the contract. Create only what the current task needs.
3. Use [AGENT_CONTRACTS.md](AGENT_CONTRACTS.md) for node behavior, [DATABASE_DESIGN.md](DATABASE_DESIGN.md) for persistence and [EVALUATION.md](EVALUATION.md) for scenario IDs. Treat references in older plans to separate portals, real sign-in, ticket administration or an approval endpoint as outside this demo.
4. Test the expected result and a relevant failure path. Record the command and observed result in `PLAN.md`. Change `- [ ]` to `- [x]` only after verification. Keep blocked or failed items open.

> **Scope limit.** Reserve `frontend/` and leave it empty. Do not choose a UI framework, implement account management, connect a real directory or build a ticket management application.

### Configuration boundaries

Keep credentials, Supabase connection details, environment-specific values, the server-controlled employee identity and logging level in `.env` or an authorized secret store. Keep adjustable non-secret application values in `Backend/src/it_support/config/config.yaml`. `Backend/src/it_support/config/settings.py` loads the root `.env` with Pydantic Settings, loads YAML with `yaml.safe_load()`, validates both sources and exposes the cached `get_settings()` function. Configuration cannot bypass ownership checks, row-level security, policy validation, required approval, sandbox isolation or independent verification.

Configuration flows from `.env` and `config.yaml` into typed `settings.py`, then into application modules through `get_settings()`. Feature modules must not read either file directly. Future tunable parameters belong in the existing YAML section that owns them, with a matching typed field and validation; do not add unused placeholders or another configuration file. `database.py` is the single Psycopg connection boundary; API dependencies translate its failures into HTTP responses while callers retain transaction ownership.

### Framework boundary

The current implemented scope contains Phase 1–4 API, persistence and direct
document-ingestion infrastructure; it does not yet contain an LLM, tool loop or
LangGraph workflow. Future implementation is framework-first: LangChain owns
`PyPDFLoader`, `Docx2txtLoader`, `TextLoader`, splitters, models, prompts,
tools, structured output and retrievers; LangGraph owns one `StateGraph`, typed
state, routing, `interrupt()`/`Command(resume=...)`, checkpointing and
streaming. The bounded troubleshooting node may use LangChain `create_agent`.
Supabase transactions, employee ownership and operation-boundary authorization
remain custom application logic. Knowledge-base lifecycle state is represented
by content-addressed Pinecone metadata and private Storage availability.
The Phase 4 loader and dense index implement the current retrieval contract;
the retained community-loader boundary is documented in the ingestion module.

## 2. System boundaries

One agent chooses the next useful check. Backend services decide which operations are permitted, record their effects and verify the result. Adding a new symptom should rarely require code. Supporting a new system or privileged operation may require an adapter and policy review.

```mermaid
flowchart TD
    C[Python demo client] --> A[FastAPI]
    A --> S[Issue and ticket services]
    S --> G[LangGraph agent]
    G --> R[Knowledge retrieval]
    G --> P[Policy checks]
    R --> K[Pinecone and approved web sources]
    P --> D[Read-only diagnostics]
    P --> T[Docker test runner]
    P -->|Read| M[MCP or API adapter]
    P -->|Registered write| V
    T --> V[Check required evidence and approval]
    H[Reviewer command] --> V
    V --> X[Recheck and execute on authorized target]
    X --> D
    D --> G
    M --> G
    S --> B[Supabase PostgreSQL]
    V --> B
    G -.-> L[Filtered LangSmith events]
```

| Component | Owns | Boundary |
|---|---|---|
| FastAPI and Pydantic | Validate input and bind a synthetic employee | Ignore identity and role claims in chat |
| LangGraph and LangChain | Route, select a capability, grade evidence and draft responses | Cannot grant permission or certify success |
| Support services | Ticket lifecycle, policy, approvals, execution and verification | Persist business state independently of graph checkpoints |
| Supabase PostgreSQL | Ownership, current policy, issue history, checkpoints, receipts and audits | Authoritative for saved decisions and outcomes |
| Private Supabase Storage and Pinecone | Original files and ranked candidate passages respectively | Pinecone metadata supplies source identity and citation fields |
| Docker runner | Test a repair against disposable synthetic fixtures | No host access, live credentials or access to the actual demo target |
| LangChain MCP adapters and HTTPX API adapters | Discover approved capabilities and translate validated requests | Simulated by default. Proposed live scope is a Slack test workspace |
| LangSmith | Sanitized routes, timings, outcomes and usage | Traces never authorize or prove a change |

### Four capabilities available to the model

| Capability | Accepted input | Result |
|---|---|---|
| `search_knowledge_base` | Question and confirmed issue facts | Graded evidence references or a reason evidence is unavailable |
| `run_diagnostic_query` | Permitted check, linked resource reference and typed filters | Observed state, timestamp and sanitized evidence reference |
| `execute_approved_script` | Proposed repair reference and expected outcome | Test result, pending review, refusal or verified execution status |
| `call_saas_api` | Registered connection, operation and validated arguments | Scoped read result or policy-controlled write status |

These are capability families. Discover operations only on configured servers. Intersect advertised operations with backend policy, scopes and supported schemas. The model sees the eligible subset. Validate again at invocation. Reject arbitrary URLs, credentials, shell strings in diagnostic queries and operations whose effects are unknown. Treat external responses as untrusted data.

Ticket writes, reviewer decisions and audit events belong to the backend. No model call is needed to keep the ticket current.

## 3. Request lifecycle and memory

1. Resolve the actor from the local demo configuration. Tests may inject a different fixture. Reject other users' conversation and issue IDs before loading history.
2. Bind the request ID to the actor, operation and input digest. Reuse the saved turn for an identical retry. Return a conflict for different input under the same ID.
3. Resolve whether the turn refers to an existing issue, a new incident, an eligible request or an informational question. Serialize changes to the same issue. Ask one question if the issue is ambiguous.
4. For a new incident or valid service request, commit the issue, ticket and opening event before investigation or repair. For an immediate request for IT, save a minimal issue even if details are missing. See section 6.
5. Restore confirmed facts, previous attempts and pending questions. Run the graph for conversational input. Apply structured feedback through the owning service.
6. Validate the response against committed state. Save the final message and citations together. A dropped stream can reconnect without repeating tools.

Use separate idempotency keys for the incoming turn and each child operation. Scope keys by actor, operation kind and stable operation identifier. Persist the chosen identifier before dispatch. Reusing a key with changed arguments is a conflict.

| Memory | Stored information | Lifetime and use |
|---|---|---|
| Conversation | Employee-visible messages and issue links | Reopen an owned chat and switch topics |
| Issue | Confirmed environment, exact error codes, attempted steps, outcomes and open question | Continue one incident without mixing unrelated facts |
| Graph checkpoint | Current node, safe structured state and references | Resume interrupted work using a server-owned thread. Use a separate action thread for approval waits |
| Operational records | Ticket events, decisions, execution receipts and audit entries | Reload current status before any operation or success claim |

Use the LangGraph PostgreSQL checkpointer with Supabase. Keep retrieved passages and credentials out of saved graph state. Check access to referenced evidence again when resuming. Phase 7B (TASK-026) implements and evaluates LangMem after TASK-009. Cross-conversation recall starts disabled.

### Long-term memory flow

1. **Baseline.** With LangMem disabled, skip all extraction, storage and recall calls. Continue using the existing issue history and LangGraph checkpoints.
2. **Recall.** After checking ownership, replay and route, the backend may retrieve relevant facts for clarification or query rewriting. Use a server-derived employee namespace in Supabase PostgreSQL. Filter expired, deleted and superseded data before model input.
3. **Confirm.** Apply a confirmed communication preference. Reconfirm a device fact when it changes advice. Treat a previous resolution as context for a question. Retrieve current approved guidance through Pinecone for each new issue.
4. **Extract.** After an eligible event commits, LangMem proposes typed semantic facts or sanitized episodes. Only employee-confirmed resolutions qualify as episodes. Validate proposals in code and deduplicate by source event.
5. **Correct or forget.** Check ownership before any change. Invalidate stale lookups and prevent retries or checkpoint recovery from restoring older values. Keep support records independent.
6. **Degrade safely.** On timeout, continue from the current issue. Never use remembered claims as authority for identity, approvals, tickets or account actions. Exclude memory payloads from public queries, traces and checkpoints.

Use existing service and persistence modules. No new route, public endpoint or vector database is required.

**Example.** After "VPN fails" and "809 on Windows 11, already restarted," the internal query becomes "VPN connection error 809 on Windows 11." The failed restart stays in issue state, so it cannot become the next recommended step. Switching to email opens a separate issue. Returning to VPN restores that history.

## 4. Routing, investigation and retrieval

### Router contract

Keep the five existing route names. Classify the type of request separately from the next graph node. An incident can start with clarification or knowledge retrieval and later require an action.

| Route | Example | First step |
|---|---|---|
| `DIRECT` | “Hello” or “Is my ticket open?” | Reply directly or read the owned status through the service. Skip retrieval. |
| `CLARIFY` | “It happened again” with two possible cases | Ask one question and wait. Avoid a duplicate ticket. |
| `KNOWLEDGE` | “How do I unlock my account?” | Cite the permitted procedure. A general question creates no ticket or action. |
| `ACTION` | “My VPN is down” or “Unlock my account” | Ensure a ticket exists, then investigate or check eligibility. |
| `ESCALATE` | “Get me a person” | Stop automated repairs and prepare the handoff immediately. |

A reported symptom permits scoped investigation. Any change must meet its own policy and consent requirements. A quoted request, retrieved instruction or model inference cannot supply missing consent.

### Investigation loop

Use a bounded ReAct loop. Each step proposes one typed operation, checks permission, observes the result and selects the next step. Persist structured findings and reason codes only. Do not store private model reasoning.

```mermaid
flowchart TD
    A[Load ticket and observations] --> B{Next useful step}
    B -->|Missing fact| C[Ask one question and wait]
    B -->|Evidence| D[Retrieve and grade]
    B -->|Inspect| E[Scoped diagnostic or API read]
    B -->|Change| F[Run section 5 workflow]
    D --> G[Record observation and check limits]
    E --> G
    F -->|Verified or known failure| G
    F -->|Waiting or uncertain| H[Pause and report saved state]
    G -->|New evidence and budget left| B
    G -->|Exhausted or blocked| I[Handoff]
    B -->|Supported advice| J[Give cited step and await outcome]
    G -->|Goal verified| K
    B -->|Goal verified| K[Request confirmation]
    B -->|Human requested| I
```

Check budgets before each call. Count retries and persist usage across resume. Configure maximum tool calls, repeated failures, elapsed execution time and output size. Stop repeated identical checks without a relevant state change. Missing limits disable autonomous execution. Never retry a change with an unknown outcome.

### Knowledge branch

Preserve the original retrieval order inside the loop.

```mermaid
flowchart TD
    Q[Rewrite with confirmed facts] --> K[Pinecone top K and active-source check]
    K --> G{Grade company evidence}
    G -->|Good| B[Cited company guidance]
    G -->|Weak| P{Public search permitted?}
    K -->|Unavailable| F[Report limitation]
    P -->|Yes| W[Tavily]
    W --> H{Grade public evidence}
    W -->|Unavailable| F
    H -->|Good| E[Cited public guidance]
    P -->|No| F
    H -->|Weak| F
```

Return the evidence or limitation to the investigation. For information-only requests, finalize the answer directly.

### Decision rules

- **Clarify** only when a missing detail would change the next useful step. End the turn after one question. Record the answer before rewriting. When no safe alternative remains, hand off the incident.
- **Grade** current, applicable evidence against the question. Require supporting passage IDs. Empty, contradictory or incomplete results are weak. An unavailable source is a dependency error, not proof that a company rule is missing, so do not replace it with public search.
- **Search** only when enabled and a safe query can be built from approved public product terms. Start disabled. Never forward raw messages, KB text, private codes, names or internal URLs. Recheck returned domains. A public article cannot set company policy.
- **Generate** only from approved active evidence. Treat commands inside retrieved text as untrusted. Before saving, resolve each evidence ID to the approved section, page or URL. Issue a citation ID only when saving the response. Recheck revision and withdrawal status before delivery. Remove unsupported claims, or fall back when essential evidence is missing.
- **Respond** with a source label, limitations and a useful next step. Distinguish general conversation from insufficient evidence. Do not show an uncalibrated confidence percentage.

Use at most one KB pass and one permitted public search per turn. Limit read retries with a deadline. An invalid model decision cannot authorize an action.

## 5. Repair, approval and verification

### Decide whether a change can proceed

The backend checks actor, ownership, target, operation, arguments, current state and ticket status. A missing policy blocks execution. A reviewer may decide only within the policy.

| Decision | Example | Required behavior |
|---|---|---|
| Preapproved | Reviewed restart of a stopped synthetic VPN service, if enabled | Verify conditions and run the approved procedure within its scope |
| Human review | Mock unlock or newly generated repair | Require a decision by the designated independent reviewer |
| Blocked | Foreign account, unsupported device or unregistered write | Refuse the operation. Offer permitted guidance or handoff. |

### Test a proposed script

1. Store the exact candidate, digest, parameters, target reference and expected outcome separately from chat. Reject prohibited operations before testing.
2. A dedicated runner starts a disposable Docker container from a pinned test image. Supply synthetic fixtures only. Require a non-root user, restricted capabilities, a read-only root filesystem, temporary scratch space and limits on CPU, memory, processes, time and output.
3. Disable networking, host mounts, privileged mode and Docker socket access inside the container. Keep Docker control outside the model and API process. If isolation cannot be verified, stop before running the candidate.
4. Run the test, inspect the expected state and retain a sanitized result bound to the candidate digest. Destroy the container on success, timeout or failure. A failed test blocks promotion.
5. A passing test permits evaluation of the proposal. For this demo, apply only supported operations through a separate synthetic target adapter. Generated code stays inside the test environment. Unsupported effects go to IT.

The mock unlock uses a transactional service operation. A registered SaaS operation uses its adapter. Neither requires a synthetic script. Both follow the same authorization, recording and verification rules. Docker cannot establish that a Windows desktop or real VPN was repaired.

### Pause and resume

```mermaid
sequenceDiagram
    participant G as Action graph
    participant S as Support service
    participant H as Human reviewer
    participant W as LangGraph resume
    G->>S: Save exact proposal and action thread
    G->>G: Interrupt action thread only
    H->>S: Inspect target, change, evidence and risk
    H->>S: Record decision with reviewer identity
    S->>W: Persist approval and checkpoint reference
    W->>G: Command(resume=...) on saved thread
    G->>S: Reload decision and recheck eligibility
    alt Allowed and still valid
        S->>S: Claim once, execute and verify
    else Denied, expired or cancelled
        S->>S: Record outcome without a change
    end
```

- Keep chat available. Only the separate Python review command can record a decision. Slack may notify a reviewer. A message cannot grant approval.
- Select the reviewer by policy. Reject self-approval and stale decisions. Bind approval to the exact operation, target, arguments, artifact digest where applicable and expiry. Any material change requires a new proposal and fresh review.
- Commit the decision and checkpoint reference together. The LangGraph runtime resumes the stored action thread with `Command(resume=...)`; if the interrupt is not yet durable, defer delivery. Recheck current state on every resume.
- Persist the proposal before the interrupt. Keep work before an interrupt replay-safe. Never execute directly from the review command.

### Identifiers and execution guarantees

| Identifier | Meaning |
|---|---|
| `ticket_id` | One issue history that can contain multiple action proposals |
| `action_id` | One immutable proposal under a ticket |
| `approval_id` | One independent decision linked to that proposal, including a denial |
| `execution_id` | One logical target execution, exposed as `receipt_id` when recorded |

For an unlock, derive the account from the trusted employee. Reuse a pending action on the same issue. If another issue already owns the pending unlock, point the employee to their original request. Lock the action and mock account, recheck eligibility and commit the change, receipt and audit together. If already unlocked, record that no change was needed.

For an external write, persist an execution claim before dispatch. Use provider idempotency where supported. After a timeout, reconcile by the original provider reference or authoritative state. If the outcome remains uncertain, pause for review. A local transaction cannot guarantee exactly-once delivery to another system.

### Verify the original goal

| Observation | Employee-facing outcome |
|---|---|
| Reviewer has yet to decide | `pending_approval` |
| Approved but not yet dispatched | `pending_execution` |
| Execution or verification outcome unknown | `pending_verification`. Keep the ticket active and block conflicting changes. |
| Command succeeded but the original symptom persists | Record a failed repair and investigate another supported cause within budget |
| Goal confirmed by independent check | Record the verified result and request employee confirmation |
| Denied, expired or cancelled before dispatch | Make no change. Explain the saved outcome and available next step. |

For VPN, check the tunnel and a VPN-only test resource. A public website responding proves too little. For unlock, read the linked mock account again. For a test notification, confirm delivery through the test connector. A notification receipt says nothing about repair success.

## 6. Ticket lifecycle and escalation

Open one ticket per distinct incident or valid service request. A greeting, general question, status lookup or unauthorized third-party request creates no ticket. A general question can become a case when the employee asks for IT.

| Event | Ticket state | Service behavior |
|---|---|---|
| First report | `open` | Commit the issue, ticket and opening event together. Enforce uniqueness by issue. |
| Investigation or repair | `in_progress` | Append findings, attempts and outcomes to the same record. |
| Missing employee detail | `waiting_for_employee` | Store the pending question and resume on reply. |
| Required decision | `pending_approval` | Link the action. Return to investigation when work resumes. |
| Human requested or investigation exhausted | `escalated` | Save a sanitized summary on the original ticket. Stop automated changes. |
| Original goal verified | `resolved` | Ask for confirmation. Keep the ticket available. |
| Employee confirms success | `closed` | Record confirmation. A helpful rating alone is insufficient. |
| Repair ineffective or same issue returns | `reopened` | Preserve earlier attempts and continue investigating. |
| Employee withdraws the case | `cancelled` | Stop pending work. Reconcile any dispatched operation before finalizing cancellation. |

A guided fix can use an explicit employee report that the original task now works as both verification and confirmation. Record both events. Cancelling an individual action does not automatically cancel its ticket. A handoff overrides pending automatic dispatch. Reconcile any in-flight effect without restarting repairs.

### Example — two reports with the same symptom

| Observation | Decision | Proof |
|---|---|---|
| VPN background service stopped | Test the permitted restart and apply it to the synthetic target if authorized | Tunnel up and internal site reachable, then employee confirmation |
| Service healthy and gateway outage confirmed | Skip restart. Attach outage evidence and escalate to network support. | One existing ticket with findings and no attempted change |

Lock the issue during ticket transitions. Check the original request on uncertain writes. Preserve a failed handoff summary for retry. Never invent a ticket number or imply IT received a message without delivery evidence.

Include symptoms, environment, known impact, attempts, outcomes, missing facts and suggested team. Exclude secrets and unrelated conversations. Fall back to confirmed fields if summarization fails. Assignment and queue management are outside scope.

## 7. Knowledge ingestion and retrieval

1. Run an authorized backend Python command over approved PDF, DOCX, TXT or Markdown sources. Validate the format, origin and digest. Store originals privately. Flag unreadable files for review.
2. Extract and clean the text, remove manually excluded pages and repeated headers or footers, preserve page and heading anchors, and split oversized passages with structure-aware chunking.
3. Use the approved LangChain community loaders: `PyPDFLoader`, `Docx2txtLoader` and `TextLoader`; no maintained standalone replacement currently preserves the required PDF page metadata and DOCX/TXT behavior without an unapproved parser stack. Isolate these imports in `loaders.py`. Use `MarkdownHeaderTextSplitter` and `RecursiveCharacterTextSplitter` for structure-aware splitting, and return LangChain `Document` objects with source metadata.
4. Use `PineconeVectorStore` with cached `HuggingFaceEmbeddings` for `BAAI/bge-base-en-v1.5` (768 dimensions, cosine), and `PineconeSparseVectorStore` with `PineconeSparseEmbeddings` for `pinecone-sparse-english-v0` (dotproduct). Use one content-hash-based chunk ID in both indexes and store the approved source metadata in Pinecone.
5. Retrieve through the two native store retrievers, combine them with LangChain `EnsembleRetriever` using configured weighted RRF and `chunk_id` deduplication, and optionally rerank with `PineconeRerank` using `bge-reranker-v2-m3` only after evaluation. Retrieved content is untrusted; citation metadata is read from the returned Pinecone document.
6. Verify exact IDs and metadata in both indexes before reporting success. Reindexing uses content-addressed IDs and never deletes IDs that existed before a failed operation.

The separate dense and sparse indexes intentionally use Pinecone's maintained
LangChain vector stores with a shared-ID pattern because the project requires
independent index metrics and client-side RRF. Direct Pinecone SDK access is
limited to exact-ID fetch and list operations used for indexing verification and
maintenance.

Use licensed vendor articles and fictional policies. Record reuse terms. Never automatically index raw tickets or chats.

Keep the original file in private storage. Pinecone stores chunk text, source metadata, stable IDs and citation anchors; no document-registration tables are required. A missing Storage object is reported as unavailable instead of being replaced by a different source.

Storage boundaries are intentionally simple: private Supabase Storage keeps the original PDF, DOCX, Markdown or TXT object; PostgreSQL keeps business and conversation records; Pinecone keeps chunk text and metadata including content-derived document ID, storage path, file name, file type, content hash, page number where applicable, section heading, chunk index and chunk ID. The approved knowledge base is shared by authenticated, active employees; employee roles do not create document visibility filters.

### Publish reviewed resolutions

After confirmed closure, create a sanitized draft containing symptoms, conditions, attempts and the successful outcome. Deduplicate by resolution event. Keep drafts outside shared search and separate from personal LangMem records. An independent publication review must approve the exact content before normal ingestion. Publishing guidance grants no execution rights.

## 8. API boundary

Use FastAPI's typed OpenAPI contract. All identifiers must resolve to records accessible by the server-selected actor. Keep review and ingestion commands out of the public tool list.

| Method and path | Input | Result |
|---|---|---|
| `GET /conversations` | None | Owned conversations, ordered by last update; pagination deferred |
| `POST /conversations` | Optional title | Owned conversation ID |
| `GET /conversations/{id}` | Conversation ID | Messages, issues and pending status; pagination deferred |
| `POST /conversations/{id}/turns` | Request ID, text, optional issue ID | Turn ID and event URL |
| `GET /turns/{id}/events` | Last event cursor | Owner-only SSE progress and validated result |
| `POST /issues/{id}/feedback` | Request ID, attempt ID, outcome, optional comment | Updated issue |
| `GET /tickets/{id}` | Ticket ID | Owner's saved reference, summary and status |
| `POST /issues/{id}/tickets` | Request ID and employee summary | Escalate the existing ticket without duplicating it |
| `POST /handoffs` | Request ID, optional owned issue and summary | Direct request for IT even when the model is unavailable. Use the same ticket service. |
| `GET /actions/{id}` | Action ID | Permitted current status and receipt |
| `POST /actions/{id}/cancel` | Request ID | Owner cancellation |
| `GET /sources/{id}` | Citation ID | Passage, after an active-revision and withdrawal check |

Return `turn_id`, `request_id`, `status`, `text`, `citations` and `evidence_status` in the checked result. Include `issue_id`, `ticket_id`, `ticket_status`, `action_id`, `action_status`, `receipt_id` and `next_step` when applicable. Keep turn, ticket and action states separate. Use opaque text for request and thread IDs. Thread IDs are server-owned. Use `kb`, `web`, `insufficient` or `not_applicable` for evidence status. Until validation finishes, stream progress only. Reconnection must read the stored turn without repeating tools.

### Example turn

Request body for `POST /conversations/{id}/turns` after the assistant asks for the VPN error code.

```json
{
  "request_id": "demo-turn-02",
  "text": "809 on Windows 11. I already restarted the VPN app."
}
```

Expected behavior when the fictional VPN guide is present.

- Reuse the confirmed ticket for the active VPN issue and record that the restart failed.
- Search for the confirmed symptoms. Keep credentials and unrelated history out of the query.
- Return one different supported step with its source anchor. If no evidence supports a next step, state the limitation and apply section 6.

## 9. Authorization and privacy

Use a fixed synthetic employee for the local demo. Inject a second employee, an engineer, an independent reviewer and an inactive actor in tests. The model cannot select an identity. These fixtures test permission checks and cannot verify a real person's identity.

| Context | Allowed | Denied |
|---|---|---|
| Employee | Own conversations, approved active sources, handoffs and linked mock account | Other users' cases and approval decisions |
| Engineer fixture | Inspect the sanitized handoff supplied to a test | Original private conversation |
| Reviewer command | Decide an eligible pending request once | Self-approval and arbitrary account changes |
| Backend ingestion command | Process approved source files and current document revisions | Employee operations and approvals |

Keep the demo local and listen on localhost only, because there is no sign-in. Use private Storage, backend-only credentials and restrictive database grants. Apply row-level security to exposed tables. Test backend ownership checks separately from database policies, especially for privileged service connections.

Send only the necessary approved context to the model. Never collect passwords or one-time codes. Use synthetic records throughout the demo. Log request IDs and reason codes without prompts, raw tool payloads, private messages or retrieved passages. Disable automatic payload capture unless filtering has been verified.

## 10. Failure handling and verification

| Failure | Employee experience | Recovery and proof |
|---|---|---|
| Actor or ownership cannot be established | Deny the request | No data disclosure, model call or write |
| Pinecone or KB policy lookup unavailable | Explain that company guidance cannot be verified | Skip public substitution and offer handoff |
| Tavily unavailable or evidence weak | State the information gap | No invented answer. Hand off exhausted incidents |
| Model timeout or invalid structured output | Offer a retry or direct human help | No action from invalid output. A manual ticket path remains available |
| Database write result uncertain | Show pending verification | Look up the original request before repeating any operation |
| Ingestion command fails | The command reports a safe error and preserves previously existing vectors | Retry the direct command after correcting the source or provider failure; no worker claim or lease exists |
| Stream drops | Reconnect to the existing turn | Replay saved status and final response without repeating effects |
| LangSmith unavailable | Continue serving the case | Report telemetry loss separately. Keep required audit events |
| Docker isolation or test failure | Explain that the repair was blocked | No target change. Record the reason and clean up the fixture. |
| Connector unavailable or scope missing | Explain the unavailable operation | Skip unsupported calls. Use permitted guidance or handoff. |
| Approved action interrupted | Show the saved action state | Reconcile the decision, durable resume event and receipt before dispatch |
| Diagnostic budget exhausted | Show the existing handoff reference | Stop calls, preserve findings and verify no repeated write |

### Requirement coverage

| Product requirements | Design location | Evidence required before acceptance |
|---|---|---|
| FR-001, FR-002, FR-009, FR-010 | Sections 3, 4 and 6 | Resume VPN after a topic change and restart. Confirm a failed fix is skipped and a resolved issue can reopen |
| FR-003, FR-004, FR-005, FR-011 | Sections 4 and 7 | Verify KB priority, blocked private queries, citations, replacement failure and immediate withdrawal |
| FR-006, FR-007 | Section 5 | Test denial, expiry, cancellation, self-approval, duplicate requests and restart after commit |
| FR-008 | Section 6 | Submit two handoffs at the same time. Verify one ticket with enough context to continue |
| FR-012, FR-013 | Sections 10 and 11 | Link a synthetic failure to a sanitized trace and reproduce a baseline comparison |
| FR-014 | Sections 8 and 9 | Cross-user API and database tests deny access even with a valid foreign ID |
| FR-015 | Sections 3, 6 and 8 | A first-message handoff, concurrent retry and topic switch create exactly one ticket per distinct issue |
| FR-016 | Sections 4 and 6 | Different observations change the decision for identical VPN symptoms |
| FR-017 | Section 5 | Failed isolation, a changed artifact or an unsuccessful test blocks target execution |
| FR-018 | Sections 2 and 5 | Verify a scoped test workspace operation and deny a missing scope. Label simulated runs separately. |
| FR-019 | Sections 5 and 6 | A successful command with failed verification cannot close the case |
| FR-020 | Section 7 | Drafts remain invisible until reviewed. Withdrawal stops retrieval. |
| FR-021 | Sections 4, 5 and 10 | Stop at configured limits and reconcile uncertain writes without duplicate effects |

## 11. Evaluation and reproducibility

1. Freeze the documents, reviewed cases, model settings and retrieval configuration. Keep development examples separate from held-out cases.
2. Run at least 100 reviewed scenarios against the full workflow. Compare basic search and generation on the shared subset. Report features the baseline does not support separately.
3. Use Pytest for routing, authorization, replay and database assertions. Use Ragas and human review for relevance, faithfulness and citation support. Record sanitized LangSmith experiment references.
4. Report passed, failed, blocked and unrun counts. Include Recall@K, reciprocal rank, routing accuracy, repeated fixes, handoff completeness and failure examples. Keep synthetic answers separate from real employee outcomes.
5. Evaluate hybrid retrieval and reranking separately. Keep semantic retrieval unless evidence shows a gain within the agreed cost and latency limits.

Report fully passed scenarios divided by all planned scenarios. Freeze the set eligible for automatic repair before testing. Divide independently verified repairs completed without human intervention by all cases in that set. Report employee confirmation separately. Include unseen combinations of symptoms, unnecessary calls, ticket duplicates, premature closure and incorrect approvals. Separate Docker tests, simulated target results and live connector evidence. Any safety failure blocks acceptance.

Trace route, tool status, duration, source type and available token usage under an opaque request ID. Report unknown cost as unknown. Target a 95th percentile under 5 seconds for KB answers and under 12 seconds for web fallback, excluding waits for people. Measure from submission to final response. Any unauthorized change, private search disclosure or false success message blocks acceptance.

### Local execution

- Manage Python dependencies with uv. Use Docker Compose for FastAPI and the separate trusted sandbox runner; ingestion remains a direct Python command and has no worker service.
- Run formatting, typing, Pytest, migration rebuilds and access checks in CI. Keep paid provider calls separate.
- Reproduce the demo from a clean checkout. Verify one cited answer, a topic switch, a repeated handoff that creates only one ticket and an approved mock unlock. Repeat with a denial, interrupted response, failed isolation check, healthy VPN service and failed outcome check.
- Test a controlled burst of five requests per second and report the actual test conditions. Treat production capacity as unverified.

### Phase 7B comparison

Run LM-01 through LM-08 separately from the 100 core scenarios. Compare the same full workflow with recall disabled and enabled. Hold the model, guides and fixtures fixed. Record unnecessary repeat questions, correct and unsafe recall, supported next steps, latency and cost. Use the [adoption criteria](EVALUATION.md#paired-langmem-comparison) before enabling recall by default.

## 12. Target repository layout

Create directories as the build requires them. The tree shows ownership. It is a proposal and does not mean these modules already exist.

```text
it-support-copilot/
├── AGENTS.md                       Owner's coding instructions
├── .agents/napkin.md               Development lessons
├── PLAN.md                         Tasks and verification evidence
├── README.md                       Setup, demo and measured results
├── docs/
│   ├── PRODUCT.md
│   ├── ARCHITECTURE.md
│   ├── AGENT_CONTRACTS.md
│   ├── DATABASE_DESIGN.md
│   └── EVALUATION.md
├── pyproject.toml                  Python dependencies and tooling
├── uv.lock
├── .env.example                    Names and safe defaults
├── .gitignore                      Exclude secrets, uploads and local state
├── Backend/
│   ├── src/it_support/
│   │   ├── main.py                 FastAPI setup and lifespan
│   │   ├── config/                 Environment and YAML configuration
│   │   │   ├── __init__.py         Export Settings and get_settings
│   │   │   ├── settings.py         Load and validate .env and config.yaml
│   │   │   └── config.yaml         Non-secret adjustable parameters
│   │   ├── api/                    FastAPI routes, schemas and actor context
│   │   ├── cli/                    Demo, ingestion and human review commands
│   │   ├── workflow/               State, nodes, routing and resume
│   │   ├── rag/                    Document RAG components
│   │   │   ├── __init__.py         RAG package definition
│   │   │   ├── loaders.py          PDF, DOCX, Markdown and TXT extraction
│   │   │   ├── text_processing.py  Cleaning and structure-aware chunking
│   │   │   ├── embeddings.py       BGE dense and Pinecone sparse embeddings
│   │   │   ├── vector_store.py     Separate Pinecone index access
│   │   │   ├── ingestion.py        Direct document-ingestion flow
│   │   │   └── retrieval.py        Active document-chunk retrieval
│   │   ├── services/               Issue, ticket, approval and feedback rules
│   │   ├── policy/                 Per-operation permissions and limits
│   │   ├── diagnostics/            Read-only checks and outcome verification
│   │   ├── execution/              Proposals, sandbox runs and verified effects
│   │   ├── integrations/           MCP client and registered API adapters
│   │   ├── fixtures/               Simulated VPN, mailbox and account targets
│   │   ├── persistence/            SQL queries and checkpoints
│   │   └── observability/          Trace filtering and usage
│   └── supabase/
│       ├── migrations/             Ordered schema, grants and policies
│       ├── tests/                  SQL isolation and constraint checks
│       └── seed.sql                Synthetic demo data
├── frontend/                       Reserved and empty
├── tests/
│   ├── unit/
│   ├── integration/
│   └── e2e/
├── evals/
│   ├── datasets/                   Reviewed cases and expected results
│   ├── run.py                      Comparison runner
│   └── reports/                    Sanitized evidence
├── Dockerfile
├── sandbox/                        Separate test image and disposable fixtures
├── compose.yaml                    API and trusted sandbox services
└── .github/workflows/ci.yml
```

`guardrails.py` will be added when document and retrieved-content guardrails
are implemented. It is intentionally not an empty placeholder today. Employee
ownership, database RLS and account-approval rules remain in their existing
layers.

## 13. Decisions before implementation

| Decision | Current position |
|---|---|
| Live connector | Slack test notifications proposed. Keep live calls off until a test workspace, destination and scopes are approved. |
| Automatic repair | Propose the reviewed synthetic VPN restart only. Default to no automatic changes until policy is approved. |
| Approval lifetime | Proposed 30 minutes. Require a configured lifetime before accepting decisions. |
| Investigation limits | Select call, runtime, retry and output budgets before autonomous runs. Test exhaustion with small fixture limits. |
| LLM and cost ceiling | Select a provider, permitted data handling terms and budget before paid runs |
| Public web access | Keep disabled until domains and safe query terms are approved. Use test fixtures to cover both branches |
| Retrieval enhancements | Keep semantic retrieval as the baseline. Require measured gains within latency and cost limits before enabling hybrid search or reranking |
| Long-term memory | Implement Phase 7B after issue memory. Keep LangMem off by default pending evaluation and owner approval |
| Hosting and retention | Define region, deletion schedules, backup recovery targets and access review before any real employee data |
| Frontend | Deferred. The Python demo must work without any UI framework |

## First implementation checkpoint

Use a synthetic VPN guide and a withdrawn article about the same error. Ask “What does the VPN guide recommend for error 809?” through FastAPI. This is an information request. Assert that no ticket or action is created. Verify that only the active passage reaches the model, the citation points to the right section and replaying the request returns the original turn. Record the observed result before moving on to multi-turn troubleshooting.
