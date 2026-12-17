# Enterprise Autonomous IT Support & Remediation Agent — Database design

**For review · Owner Rabil · `docs/DATABASE_DESIGN.md`**

Supabase PostgreSQL holds the operational record for one fictional employer. The demo uses synthetic identities and simulated repair targets. This document defines storage and transaction rules. Applied migration and verification evidence is recorded in [PLAN.md](../PLAN.md).

Read [PRODUCT.md](PRODUCT.md) for outcomes, [ARCHITECTURE.md](ARCHITECTURE.md) for service boundaries and [AGENT_CONTRACTS.md](AGENT_CONTRACTS.md) for runtime behavior.

## 0. Rules for coding agents

- **MUST** means required. **MUST NOT** means forbidden.
- Implement only the current [PLAN.md](../PLAN.md) item. Test the success and failure paths before marking it complete.
- Keep unresolved operations disabled. Section 12 separates proposed defaults from established behavior.

- Do not build user registration, sign-in, actor management, staff portals, ticket assignment or an approval endpoint.

### Invariants

| ID | Rule |
|---|---|
| INV-1 | The server selects the actor. MUST NOT trust a role, target or actor ID from chat, model output or an HTTP payload |
| INV-2 | A chat message, graph checkpoint or LangSmith trace MUST NOT be treated as proof that a target changed |
| INV-3 | Reveal a reference only after commit. Report a repair only after independent verification |
| INV-4 | A dispatch requires a current policy grant and any required independent approval. Mock unlocks and generated repairs always require approval |
| INV-5 | At most one execution per action |
| INV-6 | Approvals and committed receipts MUST NOT be changed |
| INV-7 | A database transaction MUST NOT stay open during a model call, Docker job, external request or approval wait |
| INV-8 | New tables MUST stay closed until their access policies exist |

## 1. Identity and data stores

FastAPI binds a synthetic employee from server configuration. Tests may inject a second employee, an engineer, a reviewer or an inactive actor. The human review command uses a separate reviewer fixture. There is no sign-in, so synthetic identities cannot prove who a real person is. Keep the database and demo services private.

| Store | Holds | Access |
|---|---|---|
| `employees` table (seeded) | Employee identity, role and active status | Backend and controlled tests only |
| Application tables | Conversations, issues, ticket events, decisions, receipts and document state | Ownership-checked queries and transactions |
| Private tables | Request deduplication, audit events and LangGraph checkpoints/store state | Narrow backend roles only |
| Private Storage bucket `it-support-documents` | Original documents | Authorized backend ingestion command and backend reads only |
| Pinecone | Chunk content, vectors and source metadata | Backend retrieval, with current SQL revision-state checks |
| LangSmith | Sanitized traces and experiment results | Engineering diagnostics only |

### Relationship summary

An issue groups the troubleshooting history. Its ticket tracks the employee-visible lifecycle. A turn may open the ticket, record several checks and propose multiple actions. An approval authorizes one specific proposal. A receipt records what ran. Verification establishes whether the original problem was solved.

| Example | Records written |
|---|---|
| “How do I unlock my account?” | Turn, messages and permitted citations. No new issue, ticket or approval. |
| “Unlock my account.” | One issue, one ticket and, if eligible, one pending action. The approval row does not exist yet. |
| “Get me IT” as the first message | A minimal issue and ticket with opening and handoff events. No diagnosis required. |
| VPN still fails after a restart | Keep the same ticket. Record the unsuccessful verification before trying a different permitted check. |

## 2. Conventions

- Use lowercase `snake_case`, descriptive plural table names and domain-specific
  names. Do not encode synthetic status in table names; keep it in seed data and
  fixtures instead.
- Avoid vague names, unnecessary abbreviations and prefixes such as `demo`,
  `mock`, `dummy`, `fake` and `sample`.
- Use descriptive foreign keys such as `employee_id`, `device_id`, `ticket_id`
  and `conversation_id`. Use `is_` prefixes for booleans and `_at` suffixes
  for timestamps.
- Apply the same readability rules to indexes, constraints and database
  functions.

- Default columns: `id uuid` primary key and `created_at timestamptz`. Rows that can change also have `updated_at timestamptz`. Tables that define their own primary key do not use the default `id`.
- The database sets timestamps. Compare in UTC.
- `NULL` marks a nullable column. All other columns are `NOT NULL`.
- Columns ending in `_id` are `uuid`, **except** `request_id`, `thread_id` and `vector_id`, which are `text`.
- `->` marks a foreign key.
- Fixed sets of values MUST use check constraints. Required text MUST NOT be blank.
- JSONB MUST be size-limited and schema-checked, and used for variable facts only. Ownership, permissions and operation status go in typed columns.
- Application tables are backend-only. Enable RLS on exposed tables and deny anonymous reads and writes. Internal records and checkpoints go in non-exposed schemas.
- Restrict deletion of referenced records.

## 3. Allowed values

| Column | Values |
|---|---|
| `employees.role` | `employee`, `engineer`, `reviewer` |
| `issues.kind` | `troubleshooting`, `information`, `action` |
| `issues.status` | `open`, `waiting`, `escalated`, `resolved`, `reopened`, `cancelled` |
| `conversation_turns.route` | `DIRECT`, `CLARIFY`, `KNOWLEDGE`, `ACTION`, `ESCALATE` |
| `conversation_turns.status` | Internal: `queued`, `running`. Response: `answered`, `needs_input`, `pending_approval`, `pending_execution`, `pending_verification`, `escalated`, `completed`, `denied`, `cancelled`, `expired`, `failed` |
| `conversation_turns.evidence_status` | `kb`, `web`, `insufficient`, `not_applicable` |
| `messages.speaker` | `employee`, `assistant` |
| `attempts.outcome` | `proposed`, `failed`, `resolved` |
| `attempt_feedback.outcome` | `helpful`, `ineffective`, `resolved`, `reopened` |
| `issue_events.kind` | `opened`, `handoff`, `staff_help`, `employee_confirmed`, `reopened`, `cancelled` |
| `tickets.status` | `open`, `in_progress`, `waiting_for_employee`, `pending_approval`, `escalated`, `resolved`, `closed`, `reopened`, `cancelled` |
| `ticket_events.kind` | `created`, `updated`, `diagnostic`, `approval`, `execution`, `verification`, `handoff`, `confirmed`, `reopened`, `cancelled` |
| `turn_effects.kind` | `ticket`, `action` |
| `action_requests.authorization_mode` | `preapproved`, `review_required` |
| `action_requests.status` | `testing`, `pending_approval`, `pending_execution`, `executing`, `pending_verification`, `verified`, `no_op`, `failed`, `denied`, `expired`, `cancelled` |
| `approvals.decision`, `publication_reviews.decision` | `approved`, `denied` |
| `sandbox_runs.result` | `passed`, `failed`, `blocked`, `timed_out` |
| `action_executions.result` | `succeeded`, `no_op`, `failed` |
| `execution_verifications.result` | `passed`, `failed`, `unknown` |
| `audit_events.actor_kind` | `user`, `system` |
| `request_receipts.state` | `accepted`, `committed`, `failed` |
| `request_receipts.resource_kind` | `conversation`, `turn`, `ticket`, `action`, `approval`, `attempt_feedback`, `publication_review` |

Operation names and allowed targets come from a versioned server registry. Unknown operations fail closed. Section 12 lists proposed classifications. Turn status is a historical response, ticket status is the current case state and action status belongs to one proposal. Document ingestion is a direct command; this design has no ingestion worker, lease or job table.

## 4. Employees, conversations and issues

```mermaid
erDiagram
    EMPLOYEES ||--o{ CONVERSATIONS : owns
    CONVERSATIONS ||--o{ ISSUES : separates
    CONVERSATIONS ||--o{ CONVERSATION_TURNS : contains
    ISSUES o|--o{ CONVERSATION_TURNS : contextualizes
    CONVERSATION_TURNS ||--o{ MESSAGES : records
    MESSAGES ||--o{ CITATIONS : cites
    ISSUES ||--o{ ATTEMPTS : tracks
    ATTEMPTS ||--o{ FEEDBACK : receives
    ISSUES ||--o| TICKETS : tracks
    TICKETS ||--o{ ACTION_REQUESTS : groups
```

```text
TABLE employees
  name             text
  role             text          (one role per fixture)
  is_active        boolean
RULES
  - The table supports multiple employees. Seed one permanent development employee; use temporary employee fixtures for isolation tests.
  - No credentials are stored.

TABLE conversations
  employee_id      uuid          -> employees.id   (cannot change)
  title            text          NULL
  archived_at      timestamptz   NULL
RULES
  - Archiving keeps history.

TABLE issues
  conversation_id  uuid          -> conversations.id
  kind             text
  summary          text
  confirmed_facts  jsonb
  pending_field    text          NULL
  status           text
  thread_id        text          (server-issued)
  resolved_at      timestamptz   NULL
CONSTRAINTS
  - UNIQUE (thread_id)
  - UNIQUE (id, conversation_id)

TABLE conversation_turns
  conversation_id  uuid          -> conversations.id
  issue_id         uuid          NULL -> issues.id
  request_id       text
  route            text          NULL
  status           text
  evidence_status  text          NULL
  response_snapshot jsonb        NULL (safe next step, status fields and owned references)
  error_code       text          NULL
  claim_token      uuid          NULL
  lease_until      timestamptz   NULL
  finished_at      timestamptz   NULL
CONSTRAINTS
  - UNIQUE (conversation_id, request_id)
  - UNIQUE (id, issue_id)
  - FK (issue_id, conversation_id) -> issues (id, conversation_id)
  - Partial UNIQUE (issue_id) WHERE status = 'running'

TABLE messages
  turn_id          uuid          -> conversation_turns.id
  speaker          text
  body             text
  ordinal          integer       (> 0)
CONSTRAINTS
  - UNIQUE (turn_id, ordinal)
  - One employee input and at most one final assistant message per turn.

TABLE attempts
  issue_id         uuid          -> issues.id
  turn_id          uuid          -> conversation_turns.id
  step_key         text
  instruction      text
  outcome          text
CONSTRAINTS
  - UNIQUE (turn_id, step_key)
  - FK (turn_id, issue_id) -> conversation_turns (id, issue_id)
RULES
  - MUST NOT attach to a greeting or to another issue.
  - Also store earlier attempts reported by the employee.

TABLE attempt_feedback                          (append-only)
  attempt_id       uuid          -> attempts.id
  author_id        uuid          -> employees.id
  outcome          text
  comment          text          NULL
  request_id       text
CONSTRAINTS
  - UNIQUE (author_id, request_id)
RULES
  - Only the owner of the case may add feedback.

TABLE turn_effects                              (append-only)
  turn_id          uuid          -> conversation_turns.id
  issue_id         uuid          -> issues.id
  ticket_id        uuid          -> tickets.id
  action_id        uuid          NULL -> action_requests.action_id
  kind             text
  effect_key       text
  input_digest     text
CONSTRAINTS
  - UNIQUE (turn_id, effect_key)
  - FK (turn_id, issue_id) -> conversation_turns (id, issue_id)
  - FK (ticket_id, issue_id) -> tickets (id, issue_id)
  - FK (action_id, ticket_id) -> action_requests (action_id, ticket_id)
  - action_id is present exactly when kind = 'action'.
RULES
  - One row per logical effect. Multiple effects can share a turn.
  - Persist a stable step key before dispatch. A changed digest is a conflict.

TABLE issue_events                              (append-only)
  issue_id         uuid          -> issues.id
  employee_id      uuid          NULL -> employees.id   (NULL = system)
  kind             text
  event_key        text
  turn_id          uuid          NULL -> conversation_turns.id
CONSTRAINTS
  - UNIQUE (issue_id, event_key)
  - If turn_id is set, the turn MUST belong to the same issue.
```

### Behavior rules

- General questions and greetings need no ticket. Create an issue and ticket together for each distinct report or eligible service request. Reserve `information` for optional conversation context.
- When the employee returns to a topic, restore the matching thread.
- Save the pending clarification and confirmed facts.
- Rebuild failed steps from `attempts`, never from a model guess.
- Record business links in `turn_effects`.
- A pending response ends the current chat turn. Read the action for its latest status.
- Save the final message, citations and final turn state in one transaction.
- On reconnect, read the saved response or latest status. MUST NOT run tools. Temporary progress events do not need replay.
- Process one running turn per issue. Running turns hold a renewable lease with a unique claim token and expiry.
- Recover stale work only after checking existing effects.

### Checkpoints

- Use the LangGraph PostgreSQL checkpointer in a backend-only schema. The adapter owns its tables.
- Use separate keys: `issue/{thread_id}` and `action/{thread_id}`.
- Save references and safe state. MUST NOT save credentials, raw retrieved text or private model reasoning.
- On resume, reload permissions and operation state from application tables. A checkpoint can be older than a committed action.

### Long-term memory storage · Phase 7B

TASK-026 adds a backend-only LangMem store in Supabase PostgreSQL after issue memory works. Keep it separate from the checkpoint schema and the Pinecone document index. With recall disabled, bypass all memory operations.

Use the existing PostgreSQL adapter for persistence. The following fields describe a logical record. Map them to the adapter’s namespace, key and validated value. Keep one authoritative payload.

| Field | Rule |
|---|---|
| Namespace | Derive from the active employee ID on the server. Validate source issue ownership through its conversation |
| Record key | Stable within the namespace. Use a fact name for semantic memory or an owned resolved issue and resolution event for an episode |
| Kind | `semantic` for confirmed preferences or device details. `episodic` for sanitized summaries of employee-confirmed resolutions |
| Source | Owned issue ID and stable source event key. A replay cannot create a second record |
| Payload | Typed, redacted value only. Reject credentials, third-party details, unconfirmed guesses, approval claims and raw conversations |
| Freshness | Store confirmation time, expiry and a monotonically increasing revision. Expired values are ineligible even before cleanup |

**Persistence rules**

1. Validate the actor, source, payload and current revision before a write. Serialize updates to the same employee and record key. Reject a stale revision and deduplicate an already processed source event.
2. Apply corrections as a new revision. Invalidate derived lookups. Check the stored version, expiry and owner again before returning any candidate.
3. On deletion, remove the payload and persist a minimal suppression marker in one transaction. Retain only an opaque key and revision or event boundary needed to reject replay. Remove derived entries and verify cleanup before confirming completion.
4. Ignore stale checkpoint references during restore. Earlier events must not repopulate deleted values. Only a fresh explicit confirmation may create a later revision.
5. Keep memory writes separate from ticket and account transactions. A failed memory update must never repeat an action. Permit no direct client reads or writes. Keep raw payloads out of traces.

Add a separate migration at Phase 7B for required adapter storage, access grants and replay protection. Verify isolation on a disposable database. No LangMem migration is needed for the first VPN checkpoint.

## 5. Knowledge-base storage, ingestion and citations

Knowledge-base document management is intentionally outside PostgreSQL.
PostgreSQL stores employees, devices, conversations, issues, messages,
receipts and other business records only.

```text
PRIVATE SUPABASE STORAGE OBJECT
  path             documents/<content_hash>/<file_name>
  content          original PDF, DOCX, Markdown or TXT bytes

PINECONE RECORD (written identically to dense and sparse indexes)
  chunk_id         text          SHA-256(content_hash + chunk_index)
  content          text          chunk text
  document_id      text          content hash
  file_name        text
  file_type        text
  storage_path     text          private Storage object path
  content_hash     text          source digest
  chunk_index      integer
  section_heading  text          empty when absent
  page_number      integer       omitted for non-paginated sources
  anchor           text          page or heading anchor

TABLE citations (when introduced by conversation phases)
  message_id       uuid          -> messages.id
  ordinal          integer
  chunk_id         text          Pinecone chunk identity, no document FK
  source_path      text          Storage path from retrieved metadata
  title            text
  anchor           text          nullable
CONSTRAINTS
  - UNIQUE (message_id, ordinal)
  - Only assistant messages may cite.
  - A citation must be resolved from the current retrieved result.
```

### Ingest, reindex and delete

1. The direct command validates type, size and digest.
2. Load, clean and split the source once; attach metadata to LangChain `Document` objects.
3. Upload the original under its content-addressed private Storage path.
4. Upsert the same documents and stable IDs into the dense and sparse Pinecone indexes.
5. Fetch and verify every expected ID and source metadata field before reporting success.
6. Repeated imports reuse the same content-addressed IDs. Failed operations delete only IDs that were absent before the operation; previously valid vectors are preserved.
7. `--delete` removes matching vectors from both indexes and then removes the private object. `--list` lists dense-index IDs for maintenance inspection.

There is no document registration table, revision state, activation transaction,
withdrawal marker or PostgreSQL chunk reference. Cross-provider operations are
not claimed to be atomic; failures are reported honestly and are safe to retry.

### Open a citation

- Validate the chunk ID and source metadata against the retrieved Pinecone result before inserting a citation.
- The employee MUST own the conversation. Knowledge-base visibility is shared for authenticated active employees; no employee-role document filter is used.
- Return only the validated passage and citation metadata through the API.
- If the private Storage object is missing, show "source unavailable" rather than substituting another passage.
- MUST NOT expose credentials or permanent public download links.
- Public citations MUST pass the current domain policy.

## 6. Tickets, investigation and resolution

### 6.1. Ticket records

```text
TABLE tickets
  issue_id         uuid          UNIQUE -> issues.id
  reference        text          UNIQUE, generated by the server
  summary          text          sanitized
  category         text          NULL
  priority         text          NULL
  status           text
  version          bigint        positive, increment on each transition
CONSTRAINTS
  - UNIQUE (id, issue_id)
  - A ticket keeps its issue and public reference across reopening.

TABLE ticket_events                             (append-only)
  ticket_id        uuid          -> tickets.id
  sequence_no      bigint        positive
  request_id       text
  event_key        text
  kind             text
  status_after     text          same domain as tickets.status
  summary          text          NULL
  action_id        uuid          NULL
CONSTRAINTS
  - UNIQUE (ticket_id, sequence_no)
  - UNIQUE (ticket_id, event_key)
  - FK (action_id, ticket_id) -> action_requests (action_id, ticket_id)
```

A single request can produce several events. For example, a first-message handoff appends both `created` and `handoff`. Derive a stable event key from the operation and event type. Use the ticket version as the sequence number. Store the state change, event and applicable turn effect together.

### 6.2. Transactions

1. **Open or resume.** Authorize the conversation and lock it while resolving a new issue. Replay the accepted operation first. Recheck active matches under the lock. Ask for clarification on ambiguous matches. Commit the new issue, ticket, initial events and any turn link together. A second write to the same issue must reuse its ticket.
2. **Investigate.** Lock the issue and ticket. Record attempts, sanitized observations and any pending employee question. A repeated symptom alone cannot justify a new ticket. A different problem can.
3. **Hand off.** Use the same ticket for automatic or manual escalation. Store symptoms, environment, impact, attempts, results and unanswered questions. Leave unknown fields empty. Block pending dispatch and reconcile in-flight effects. A saved handoff does not establish staff receipt or assignment.
4. **Resolve.** A passed independent goal check moves the ticket to `resolved`. Record confirmation before `closed`. For a guided step, explicit employee confirmation can supply both events atomically. A helpful rating cannot.
5. **Reopen or cancel.** Reopen the same ticket and clear the current resolution timestamp while preserving history. Cancel a withdrawn case only after reconciling outstanding work. Cancelling a proposal alone leaves the ticket available.

| Ticket state | Issue projection | Meaning |
|---|---|---|
| `open`, `in_progress` | `open` | Investigation or verification active |
| `waiting_for_employee`, `pending_approval`, `resolved` | `waiting` | Detail, decision or employee confirmation required |
| `escalated` | `escalated` | Saved handoff |
| `closed` | `resolved` | Confirmed fix. Set `issues.resolved_at`. |
| `reopened`, `cancelled` | Same value | History retained |

For ticketed issues the service derives the projection in the same transaction. Never accept independent status changes from the model. Later worker results cannot silently reopen a cancelled case or close an escalated one.

### 6.3. Bounded investigation

```text
TABLE private.investigations
  ticket_id        uuid          -> tickets.id
  episode_no       integer       positive
  limits           jsonb         validated immutable budget snapshot
  calls_used       integer       nonnegative
  retries_used     integer       nonnegative
  failures         integer       nonnegative
  elapsed_ms       bigint        nonnegative
  ended_at         timestamptz   NULL
  UNIQUE (ticket_id, episode_no)
  Partial UNIQUE (ticket_id) WHERE ended_at IS NULL

TABLE private.diagnostic_steps
  investigation_id uuid          -> private.investigations.id
  step_key         text
  check_name       text
  target_ref       text
  input_digest     text
  outcome_code     text          NULL until observed
  finding          jsonb         NULL, redacted bounded fields only
  observed_at      timestamptz   NULL
  UNIQUE (investigation_id, step_key)
```

Reserve each call under the investigation lock before dispatch. Charge retries as separate calls. Track elapsed work across attempts, exclude human waits and enforce per-call deadlines. A replay reuses its reservation. Save the observation and ticket event together. Do not repeat identical checks without changed evidence. On exhaustion, stop new calls and save the handoff. Preserve recording and reconciliation of prior effects.

Reconnections and new messages cannot reset budgets. A genuinely reopened episode may start a new budget after the previous one ends. No raw commands, full logs, credentials or private reasoning enter these tables.

### 6.4. Outcome metric

For the demo, freeze which scenarios qualify for automatic repair before running tests. Divide independently verified repairs completed without human intervention by that full eligible set. Count employee confirmations separately. The following pilot measure uses a different denominator.

- Record the first handoff and employee confirmation in `issue_events`.
- A `helpful` rating never closes an issue.
- Metric from [PRODUCT.md](PRODUCT.md): count distinct `troubleshooting` issues opened in the window.
- Solved = confirmed by the employee, with no handoff or staff help.
- Keep abandoned and escalated issues in the total.
- Remove unresolved reopenings from the solved count and report them separately.
- Count issues, not messages.

### 6.5. Reviewed resolutions

| Record | Required fields and constraints |
|---|---|
| `private.resolution_drafts` | `confirmation_event_id` unique FK to `ticket_events.id`. Require a confirmed closure. Retain one draft identity per confirmation. |
| `private.draft_revisions` | `draft_id` FK to the draft, positive `ordinal`, sanitized `content`, `digest`. Unique draft and ordinal. Content includes symptoms, conditions, attempts and verification. |
| `private.publication_reviews` | `draft_revision_id` unique FK to the exact revision, `reviewer_id` FK to an active independent reviewer, `decision`, `decided_at`, `request_id`. Immutable. |
| `private.publication_links` | `review_id` unique FK to an approved publication review, `content_hash` and `chunk_id` values for the reviewed Pinecone content. Check the content digest before publication. |

Keep drafts outside shared search. Changes to content require a new revision and fresh review. Reject self-review by the source employee. A reopened case invalidates pending publication until reviewed again. Use section 5 for indexing, replacement and withdrawal. Approval to publish never authorizes a repair. Personal LangMem episodes stay separate.

## 7. Action proposals, approval and execution

### 7.1. Identifiers

| Identifier | What it identifies | Cardinality |
|---|---|---|
| `action_id` | One immutable proposal under a ticket | Many per ticket or turn |
| `approval_id` | A recorded human decision, including a denial | Zero or one per proposal |
| `execution_id` | The committed result of one logical target operation | Zero or one per proposal |
| `receipt_id` | API name for the recorded `execution_id` | No additional row |
| `request_id` | Opaque caller retry key | Separate from all four fields above |

An approval controls one exact proposal. Automatic execution requires an explicit preapproved policy. Never fabricate a human decision for an automatic action.

```mermaid
erDiagram
    TICKETS ||--o{ ACTION_REQUESTS : groups
    ACTION_REQUESTS ||--o{ SANDBOX_RUNS : tests
    ACTION_REQUESTS ||--o| APPROVALS : receives
    ACTION_REQUESTS ||--o| EXECUTION_CLAIMS : reserves
    EXECUTION_CLAIMS ||--o| ACTION_EXECUTIONS : produces
    ACTION_EXECUTIONS ||--o{ EXECUTION_VERIFICATIONS : checks
```

### 7.2. Accounts, devices and immutable proposals

```text
TABLE accounts
  employee_id      uuid          UNIQUE -> employees.id
  is_locked        boolean
  UNIQUE (id, employee_id)

TABLE devices
  employee_id              uuid          -> employees.id
  name                     text
  manufacturer             text
  model                    text
  operating_system         text
  os_version               text
  processor                text
  ram_capacity_mb          integer
  storage_capacity_gb      integer
  storage_type             text
  system_architecture      text
  installed_applications   jsonb         validated application names and versions
  last_synchronized_at     timestamptz
  created_at               timestamptz
  updated_at               timestamptz
RULES
  - Store static laptop specifications only. Keep dynamic diagnostics separate.
  - Seed one synthetic laptop linked to the permanent development employee.

TABLE action_requests
  action_id        uuid          PK
  issue_id         uuid          -> issues.id
  ticket_id        uuid          -> tickets.id
  requester_id     uuid          -> employees.id
  account_id       uuid          NULL -> accounts.id
  device_id        uuid          NULL -> devices.id
  connection_ref   text          NULL, registered test connection
  origin_turn_id   uuid          -> conversation_turns.id
  thread_id        text          UNIQUE, server-owned
  proposal_key     text
  operation        text          registered operation
  arguments        jsonb         normalized, no secrets
  expected_outcome text          registered success check
  policy_revision  text
  schema_digest    text
  authorization_mode text
  reviewer_scope   text          NULL for preapproved operations
  artifact_digest  text          NULL for non-script operations
  proposal_digest  text
  status           text
  expires_at       timestamptz
CONSTRAINTS
  - UNIQUE (ticket_id, proposal_key)
  - UNIQUE (action_id, ticket_id)
  - UNIQUE (action_id, proposal_digest)
  - FK (ticket_id, issue_id) -> tickets (id, issue_id)
  - FK (origin_turn_id, issue_id) -> conversation_turns (id, issue_id)
  - FK (account_id, requester_id) -> accounts (id, employee_id)
  - FK (device_id, requester_id) -> devices (id, employee_id)
  - Exactly one of account_id, device_id and connection_ref is present.
  - Only account unlock uses account_id. It requires human review.
  - One account unlock per account across all owned issues.
```

Use a partial unique index for non-null accounts in `pending_approval`, `pending_execution`, `executing` or `pending_verification`. Resolve an existing account request before creating a duplicate. Reuse it on the same issue. For a different owned issue, direct the employee to the original request without linking a foreign action.

The service verifies requester ownership through the ticket and conversation. The proposal digest binds requester, exact target, operation, normalized arguments, outcome check, policy and schema revisions, review scope, expiry and artifact digest. Only status and modification time can change. A material change invalidates pending dispatch and requires a fresh proposal. Reject unknown network destinations and disallowed arguments.

Keep the approved operation registry and policy definitions in versioned server configuration. Store operation names, scope and revision references for auditing. Credentials stay outside the database. Disable live connectors by default.

### 7.3. Docker tests and review records

```text
TABLE private.sandbox_runs                       (immutable result)
  action_id        uuid          -> action_requests.action_id
  run_key          text
  proposal_digest  text
  artifact_digest  text
  image_digest     text
  fixture_digest   text
  isolation_ok     boolean
  result           text
  outcome_code     text
  finished_at      timestamptz
  UNIQUE (action_id, run_key)
  FK (action_id, proposal_digest) -> action_requests (action_id, proposal_digest)
  CHECK (result <> 'passed' OR isolation_ok)

TABLE approvals                                 (immutable)
  approval_id      uuid          PK
  action_id        uuid          UNIQUE -> action_requests.action_id
  proposal_digest  text
  reviewer_id      uuid          -> employees.id
  decision         text
  reason           text          NULL, sanitized
  decided_at       timestamptz
  FK (action_id, proposal_digest) -> action_requests (action_id, proposal_digest)

TABLE private.langgraph_checkpoints
  thread_id        text          UNIQUE
  checkpoint_id    text          UNIQUE
  state_ref        text
  created_at       timestamptz
```

Keep candidate bytes in a restricted, content-addressed artifact store separate from searchable documents. Never put script bodies or raw runner output in chat, checkpoints, logs or traces. The runner receives a synthetic fixture and no database credentials. Enforce the Docker isolation contract before running. Destroy the container on every exit path.

A script proposal needs a passing result for the exact artifact, proposal, image and fixture. Reject expired or mismatched results. A generated candidate always requires independent review. Generated code stays in Docker. Only a registered adapter may apply the reviewed effect to the separate synthetic target. Native mock unlocks and registered API operations need no script test.

Persist the approval decision and LangGraph checkpoint reference before resuming. Use one stable resume key per action decision or preapproved dispatch. `Command(resume=...)` is replay-safe and reloads the authoritative action state; no workflow lease or job table is required.

### 7.4. Execution and proof

```text
TABLE private.execution_claims                    (immutable)
  action_id        uuid          PK -> action_requests.action_id
  dispatch_key     text          UNIQUE
  proposal_digest  text
  claimed_at       timestamptz
  FK (action_id, proposal_digest) -> action_requests (action_id, proposal_digest)

TABLE action_executions                         (immutable)
  execution_id     uuid          PK
  action_id        uuid          UNIQUE -> private.execution_claims.action_id
  result           text
  provider_ref     text          NULL
  locked_before    boolean       NULL
  locked_after     boolean       NULL
  error_code       text          NULL
RULES
  - Require both lock flags for mock_unlock and neither for other operations.
  - A mock unlock changes true to false. A no-op preserves false.
  - A confirmed failed operation records the known outcome and error code.

TABLE private.execution_verifications             (append-only)
  execution_id     uuid          -> action_executions.execution_id
  check_key        text
  check_name       text
  observed_at      timestamptz
  result           text
  evidence_ref     text          NULL, sanitized reference
  UNIQUE (execution_id, check_key)

TABLE private.audit_events                       (append-only)
  employee_id      uuid          NULL -> employees.id
  actor_kind       text
  object_kind      text
  object_id        uuid
  event            text
  request_id       text
  event_key        text          UNIQUE
  outcome          text
RULES
  - employee_id is required for employee events and absent for system events.
  - Keep opaque identifiers and validated codes only.
```

A dispatch claim prevents a second worker from sending the same operation. A receipt records a known execution result. A successful receipt can coexist with a failed independent check. Preserve both. Repeated checks use stable keys and append new observations only when warranted.

### 7.5. State transitions

| Current state | Allowed next states |
|---|---|
| New proposal | `testing` for a script, otherwise `pending_approval` or explicitly permitted `pending_execution` |
| `testing` | `pending_approval`, `pending_execution` for an eligible reviewed artifact, `failed`, `cancelled`, `expired` |
| `pending_approval` | `pending_execution`, `denied`, `cancelled`, `expired` |
| `pending_execution` | `executing`, `denied`, `cancelled`, `expired` |
| `executing` | `pending_verification`, `failed` |
| `pending_verification` | `verified`, `no_op`, `failed`. Remain pending while uncertain. |
| Terminal states | `verified`, `no_op`, `failed`, `denied`, `expired`, `cancelled` have no outgoing transitions |

An approved action waiting for dispatch is `pending_execution`. Use `pending_verification` only for an uncertain effect or outstanding check. Map a verified result or verified no-op to turn status `completed`. Ticket closure is a separate decision.

### 7.6. Transactions and recovery

Use short transactions. Acquire shared business locks in the same order across handlers, starting with conversation when necessary, then issue, ticket, action and target. Recheck state after locking. Never hold a transaction across a provider call.

1. **Propose.** Validate ticket, target, eligibility, policy and budgets. If the linked mock account is already unlocked, report the verified no-op without inventing an action or receipt. Otherwise save the proposal, effect and audit atomically. Persist before interrupting the action thread.
2. **Test.** Run the isolated test outside SQL. Commit its result against the matching proposal. A failed test or isolation failure prevents dispatch. Resume only with a valid matching result. A stale result cannot revive a cancelled action.
3. **Decide.** The reviewer command supplies a separate active actor and retry key. Require the configured scope, independence, pending state, correct digest and unexpired deadline. Serialize competing decisions with cancellation. Commit the decision, status, ticket event, audit, request receipt and durable resume job together. Preapproved dispatch queues work without a fabricated approval.
4. **Resume.** After the interrupt and checkpoint are durable, resume the saved thread with `Command(resume=...)`. Reload the stored decision and action state. Denial ends the wait without dispatch. Replayed resumes are idempotent and reconcile the authoritative receipt before any retry.
5. **Cancel or expire.** Permit owner cancellation before dispatch. Expire overdue unclaimed proposals. A handoff, withdrawn permission or changed policy blocks dispatch even after approval. Preserve historical decisions. Reconcile claimed operations before deciding the final outcome.
6. **Dispatch.** Revalidate actor, ownership, ticket, target state, approval, expiry, schema, policy, sandbox proof and budget. Require a matching approved decision for review-required actions. Refuse conflicting unresolved changes. Commit one claim, transition and audit. For a local mock change, include the target update, immutable receipt and transition to verification in the same transaction.
7. **External operation.** After claim commit, call only the registered adapter with the original dispatch key. Store the known result in a new transaction. On timeout or worker loss, reconcile with the provider using that key or authoritative target state. Never blindly resend. An ambiguous result stays pending for review. Local uniqueness cannot guarantee exactly-once external delivery.
8. **Verify.** Read the target independently. For VPN, require both a tunnel and access to the VPN-only test resource. For unlock, reread the linked account. A connector delivery receipt proves only message delivery. Commit the check, action state, ticket event and audit together. A failed goal check leaves the case active. Reconcile pending records on restart before new dispatch.

## 8. Request replay and access control

### 8.1. Retry keys

```text
TABLE private.request_receipts
  employee_id      uuid          -> employees.id
  operation        text
  request_id       text
  input_digest     text          normalized operation, target and safe payload
  state            text
  resource_kind    text          NULL
  resource_id      uuid          NULL
  error_code       text          NULL
  PRIMARY KEY (employee_id, operation, request_id)
  CHECK resource_kind and resource_id are both present or both absent
```

| Scope | Stable key | Replay behavior |
|---|---|---|
| API or reviewer submission | Actor, operation and opaque request ID | Return the owned result reference for identical input. Reject a changed digest. |
| Child effect inside chat | Turn and stable effect key | Reuse the linked ticket or proposal. Never consume the parent receipt again. |
| Ticket event | Ticket and event key | Distinguish multiple events within one turn. |
| Target dispatch | Action and unique dispatch key | Load the existing claim and reconcile the result. |
| System work | Event type, object and stable occurrence | Reuse the audit key across retries. Do not invent a user actor. |

Authorize before lookup and again before returning any replay. Sanitize input before persistence, digesting, model use and tracing. Reject suspected credentials when safe removal is uncertain. Never store passwords or one-time codes.

For a chat submission, insert the `accepted` receipt with the queued turn and reference. Finalize it as `committed` with the checked result or `failed` with a safe error. A retry observes the original turn. Direct writes commit their receipt with the change. Validate every resource kind through an owned lookup. A failure after an earlier successful child write must not erase or duplicate that effect.

**Example** — A turn with request ID `demo-turn-02` opens a ticket and proposes an unlock. It has one parent receipt, two effect rows keyed `ticket.open` and `action.1`, and separate opening and proposal events. Review has its own request ID. Replaying the original turn returns the same IDs without creating another request.

### 8.2. Access matrix

| Context | Allowed | Denied |
|---|---|---|
| Employee | Owned issues, eligible evidence, own ticket, own action status and verified outcomes | Other users' issues, arbitrary account targets, decision writes |
| Engineer fixture | Sanitized handoff given by the test harness | Raw chats, approval decisions |
| Reviewer command | Pending request details, one independent decision | Self-approval, direct account changes |
| Backend ingestion command | Permitted source files, revisions and document chunks | Support actions, employee history |
| Sandbox container | Disposable synthetic fixture only | Database, host files, credentials and network |
| LangGraph runtime | Scoped checkpoints, approved resume and verification procedures | Creating approvals or altering immutable evidence |
| Publication reviewer | Sanitized draft and exact revision | Raw case history and operational approval through publication |
| Graph runtime | Scoped checkpoints, checked service operations | Arbitrary SQL, unrestricted source reads |

### 8.3. Controls required before exposure

1. API clients MUST NOT get database credentials. Resolve the active fixture on the server and limit reads and writes to its operations. Reject forged actor and role fields.
2. Check child ownership through the parent chain. Example: a feedback author must own the conversation reached through attempt and issue. A staff role alone never passes.
3. Give engineer tests only the sanitized ticket. A ticket reference grants no access to private conversations.
4. Keep privileged credentials on the server. Code that bypasses RLS MUST enforce the same conditions. Elevated database functions use schema-qualified objects, a fixed search path and explicit execute grants. Client roles MUST NOT execute approval functions.
5. Use a private bucket with backend-only access. Employees MUST NOT list raw files. Test database, Storage and API access separately.

## 9. Indexes

Use existing primary and unique indexes first. Add the following access paths only where they are not already covered.

| Query | Index |
|---|---|
| Recent chats and ordered history | `conversations(employee_id, updated_at DESC, id)`, `conversation_turns(conversation_id, created_at, id)` |
| Resume an issue and check earlier fixes | `issues(conversation_id, updated_at DESC)`, `attempts(issue_id, created_at)`, `issue_events(issue_id, created_at)` |
| Ticket lookup and replay | Existing unique keys on issue, reference and `(ticket_id, sequence_no)` |
| Approval review and reconciliation | `action_requests(status, expires_at)`, `action_requests(requester_id, created_at)` |
| Resume work | LangGraph checkpoint lookup by `thread_id` and `checkpoint_id`, plus the immutable action/receipt records |
| Action history | `action_requests(ticket_id, created_at)`, `turn_effects(action_id)` where present |
| Verification and diagnostics | `private.execution_verifications(execution_id, observed_at)`, `private.diagnostic_steps(investigation_id, observed_at)` |
| Audit lookup | `private.audit_events(object_kind, object_id, created_at)` |

Check query plans with realistic synthetic data. Add more indexes only for measured costs. Use connection pooling and short transactions. No vector extension is needed, because retrieval uses Pinecone.

## 10. Migrations and recovery

Run in this order.

1. Restricted schemas, grants, `employees`, `private.request_receipts`. Seed one permanent employee for development; use temporary employee fixtures for isolation tests.
2. `conversations`, `issues`, `conversation_turns`, `messages`, `attempts`, `attempt_feedback`, `issue_events`, with composite constraints and turn claims.
3. Private Storage bucket configuration. Then `citations`, which references `messages` and Pinecone chunk IDs as text only.
4. Create `tickets`, `private.audit_events`, `accounts` and `devices`. Create `action_requests` before referencing it in `ticket_events` and `turn_effects`.
5. Add `private.investigations`, `private.diagnostic_steps`, `private.sandbox_runs`, `approvals`, `private.execution_claims`, `action_executions` and `private.execution_verifications` in this order. Initialize LangGraph checkpoint tables through its adapter; do not create a workflow job or lease table.
6. Create the draft, draft revision, publication review and publication link tables from section 6.5. Grant service procedures only after their dependencies exist.
7. Initialize checkpoint tables through the adapter. Introduce LangMem separately in Phase 7B. Verify grants, ownership, isolation and replay behavior before exposing any operation.

**Upgrading an existing demo**

Inventory legacy rows and back up the database first. Backfill ticket links only for confirmed incidents and eligible requests. Preserve original IDs, decisions, receipts and source anchors. Reconstruct prior claims only from verified receipts. Quarantine ambiguous operations for manual review. Never dispatch an old request during migration. Validate counts, orphan checks and uniqueness before enabling new constraints. Test the upgrade and restoration on an isolated copy.

**Migration checks**

- Keep new resources closed until policies exist.
- Work on an empty database and on one with synthetic records.
- Keep audit history, approvals, receipts and citation anchors.
- Not cascade account deletion through these records.

Fictional seed data is for development and tests only.

Before using real data, decide retention, deletion, backup frequency and recovery targets. Restore into an isolated environment first. Match content hashes with original files and Pinecone vectors, reclaim expired leases and check action receipts before resuming execution. Keep LangSmith traces separate from business audit history.

## 11. Acceptance checks

| Check | Requirements | Test | Expected result |
|---|---|---|---|
| DB-01 | FR-001, FR-002, FR-009 | Change topics, restart, return to an earlier VPN issue, try a cross-issue write | Correct question and failed fixes restored. Mismatched turn rejected |
| DB-02 | FR-003, FR-004, FR-005, FR-011 | Fail a replacement, withdraw the old source, reopen its citation | Failed replacement keeps the original until withdrawal. Stale vectors cannot expose it. Public links follow policy |
| DB-03 | FR-006, FR-007 | Request, approve, execute, reconnect | Three separate identifiers. The decision and execution claim reference the action. The receipt references the claim. Agent receipt equals `execution_id`. Reconnect creates no rows |
| DB-04 | FR-006, FR-007 | Self-review, another employee's target, cancel against approval, expiry, restart, repeated execution | Invalid operations rejected. At most one valid receipt and one mock change |
| DB-05 | FR-008 | Manual and automatic handoffs at once, then replay after a lost response | Exactly one active ticket. No duplicate event for the same request |
| DB-06 | FR-010, FR-013 | Compare confirmed, abandoned, escalated and reopened fixtures | Each issue counted once. Metric can be rebuilt from events |
| DB-07 | FR-012 | Disable trace export during a valid action | Audit and receipt still commit. No private data needed to link records |
| DB-08 | FR-014 | Inject second employee, engineer, reviewer and inactive actor. Try to override the actor in a request | Other users' records, forged roles, self-approval and unauthorized file reads fail with no side effects |

### Phase 7B storage checks

| Check | Test | Required result |
|---|---|---|
| DB-09 | LM-01 and LM-02, repeated extraction | One current record per key. Only confirmed facts and resolved episodes are eligible |
| DB-10 | LM-03 and LM-04, correction and clock advance | Older writes cannot revive corrected values. Expired values are excluded |
| DB-11 | LM-05 and LM-06, foreign access, deletion and replay | Cross-employee reads and writes fail. Restart cannot restore deleted payloads |
| DB-12 | LM-07 and LM-08, unsafe proposals and outage | No sensitive memory is saved. Business records remain correct |

Run these checks separately from the 100 core scenarios. See [EVALUATION.md](EVALUATION.md#long-term-memory-experiment).

### Investigation and repair checks

| Check | Requirement | Test | Expected result |
|---|---|---|---|
| DB-13 | FR-015 | Submit a first-message handoff twice. In a separate case, open a ticket and request an unlock in the same turn. | One ticket per issue, separate event keys and no conflict between parent receipt and child effects. |
| DB-14 | FR-016 | Run the same VPN symptom against a stopped service and a healthy service during an outage. | Distinct findings persist. Only the stopped service produces a restart proposal. |
| DB-15 | FR-017 | Fail isolation, change the candidate after a pass, then try a sandbox pass without approval. | No dispatch claim or target change. The test result stays linked to the original artifact. |
| DB-16 | FR-018 | Revoke a connector scope before dispatch. Separately simulate a lost response after provider acceptance. | Revocation blocks the call. The uncertain write retains its original claim and cannot be blindly retried. |
| DB-17 | FR-019 | Return a successful restart receipt while the VPN-only resource remains inaccessible. | The receipt remains immutable. Failed verification leaves the ticket active without a closure event. |
| DB-18 | FR-020 | Replay a confirmed resolution, change its content, then publish reviewed content and delete it. | One draft per confirmation. Only reviewed indexed content is retrievable; deleted content is unavailable. |
| DB-19 | FR-021 | Restart while calls are reserved, exhaust limits and redeliver the same resume job. | Counters survive restart. Exhaustion records a single handoff. Duplicate dispatch is blocked. |
| DB-20 | FR-006, FR-007, FR-015 | Race review against cancellation and handoff. Crash after decision commit and before resume. | One decision at most. Durable recovery observes the winning state and never dispatches a blocked action. |

Run concurrent cases with independent connections. Verify persisted row counts and history after reconnecting. Record blocked tests separately. These checks are specifications, not measured results.

## 12. Decision register

The original O-series identifiers remain available for cross-reference. Proposed defaults require review before implementation.

| ID | Topic | Decision or remaining question |
|---|---|---|
| O-1 | Nested retries | One parent receipt per actor, operation and request. Use multiple stable effect keys under a turn. See section 8.1. |
| O-2 | Audit identity | Give each logical reviewer command its own retry key. For system events, derive a stable request key from object, event and occurrence. Keep the actor kind explicit. |
| O-3 | Permission revoked | Before dispatch, record refusal and audit without an execution receipt. After dispatch, reconcile the actual outcome. |
| O-4 | Category and priority | Proposed optional values are `network`, `application`, `access`, `other` and `low`, `normal`, `high` respectively. Leave unknown values null pending review. |
| O-5 | Request receipt values | Proposed domains appear in section 3. The resource pair is mandatory for accepted or committed operations. |
| O-6 | Expiry and limits | A 30-minute approval lifetime is proposed. Decide lease durations, deadlines, retry budgets, output limits and test freshness before enabling affected operations. |
| O-7 | Reopening | Set both issue and ticket to `reopened`. Preserve previous resolution events. Escalate only on a separate handoff. |
| O-8 | Document withdrawal | Use the ingestion command with an authorized operator. Commit SQL withdrawal and cleanup scheduling together. |
| O-9 | Sensitive input | Sanitize at API ingress before hashing, storing, tracing or model use. Reject unsafe input that cannot be reliably sanitized. |

Keep automated changes, live connectors, public search and LangMem disabled until their separate activation conditions are met. Choose artifact retention and deletion rules before retaining generated candidates beyond a test run.
