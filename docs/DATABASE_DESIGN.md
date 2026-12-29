# Enterprise Agentic IT Support Copilot — Database Design

## 1. Overview

The project uses Supabase PostgreSQL for structured application data,
Supabase Storage for original knowledge documents and Pinecone for
searchable chunks and embeddings.

This schema supports the approved AI engineering portfolio scope.
It does not require enterprise device management or automated
knowledge publication infrastructure.

## 2. Storage Responsibilities

| Storage | Responsibility |
| --- | --- |
| Supabase PostgreSQL | Employees, conversations, issues, tickets, approvals and execution records |
| Supabase Storage | Original documents and source eligibility markers |
| Pinecone | Chunk text, metadata, dense and sparse vectors |
| LangGraph Checkpoints | Persistent workflow state and approval recovery |
| LangSmith | Sanitized tracing and evaluation results |

Do not duplicate document content or embeddings in PostgreSQL.

## 3. Active Table Inventory

### Public Schema

| Table | Purpose |
| --- | --- |
| employees | Synthetic employee and reviewer identities |
| accounts | Synthetic account state for mock unlock |
| conversations | Employee conversation sessions |
| issues | Individual support problems and confirmed context |
| conversation_turns | Request processing and response persistence |
| messages | Employee and assistant messages |
| citations | References supporting saved answers |
| tickets | Support ticket lifecycle |
| ticket_events | Ticket history, troubleshooting events and handoff |

### Private Schema

| Table | Purpose |
| --- | --- |
| request_receipts | Request idempotency |
| investigations | Persistent investigation limits and counters |
| diagnostic_steps | Authorized observations and diagnostic replay |
| action_requests | Exact action proposals and lifecycle |
| approvals | Independent reviewer decisions |
| execution_claims | Duplicate execution prevention |
| action_executions | Actual operation receipts |
| execution_verifications | Independent outcome checks |

### Table Count

| Category | Count |
| --- | ---: |
| Public application tables | 9 |
| Private application tables | 8 |
| Total active application tables | 17 |
| Framework-managed checkpoint tables | 4 |

Existing retired tables are excluded from the active count.
Their physical removal is not required for portfolio completion.

## 4. Entity Relationships

```mermaid
erDiagram
    EMPLOYEES ||--o{ CONVERSATIONS : owns
    EMPLOYEES ||--o| ACCOUNTS : owns
    EMPLOYEES ||--o{ REQUEST_RECEIPTS : submits

    CONVERSATIONS ||--o{ ISSUES : contains
    CONVERSATIONS ||--o{ CONVERSATION_TURNS : contains
    ISSUES o|--o{ CONVERSATION_TURNS : contextualizes

    CONVERSATION_TURNS ||--o{ MESSAGES : records
    MESSAGES ||--o{ CITATIONS : references

    ISSUES ||--o| TICKETS : tracks
    TICKETS ||--o{ TICKET_EVENTS : records

    TICKETS ||--o{ INVESTIGATIONS : investigates
    INVESTIGATIONS ||--o{ DIAGNOSTIC_STEPS : observes

    TICKETS ||--o{ ACTION_REQUESTS : contains
    ACTION_REQUESTS ||--o| APPROVALS : reviewed_by
    ACTION_REQUESTS ||--o| EXECUTION_CLAIMS : reserves
    EXECUTION_CLAIMS ||--o| ACTION_EXECUTIONS : records
    ACTION_EXECUTIONS ||--o{ EXECUTION_VERIFICATIONS : verifies
```

## 5. Schema Conventions

- Use lowercase snake_case names.
- Use UUIDs for application record identifiers.
- Use text for request IDs, thread IDs and vector references.
- Use timestamptz for timestamps.
- Use JSONB for validated variable facts, arguments and observations.
- Preserve primary keys, foreign keys and unique constraints.
- Reuse existing indexes and timestamp triggers.
- Restrict deletion of referenced historical records.

In the following definitions, `?` denotes a nullable field.

Existing applied migrations remain the authoritative physical schema.
Do not recreate tables solely to match documentation.

## 6. Identity Tables

### 6.1 employees

```text
id                 uuid PK
name               text
role               text
is_active          boolean
created_at         timestamptz
updated_at         timestamptz
```

Supported roles:

- employee
- engineer
- reviewer

Use server-bound synthetic employee identities.

Passwords, authentication tokens and real account credentials
are not stored here.

### 6.2 accounts

```text
id                 uuid PK
employee_id        uuid FK → employees.id
is_locked          boolean
created_at         timestamptz
updated_at         timestamptz
```

Constraints:

- One synthetic account per employee.
- Employee ownership is required.
- Preserve the composite account ownership constraint.

This table supports only the controlled mock account unlock.
Real external account state belongs to the connected system.

## 7. Conversation Tables

### 7.1 conversations

```text
id                 uuid PK
employee_id        uuid FK → employees.id
title              text?
archived_at        timestamptz?
created_at         timestamptz
updated_at         timestamptz
```

Each conversation belongs to one employee.

### 7.2 issues

```text
id                 uuid PK
conversation_id    uuid FK → conversations.id
kind               text
summary            text
confirmed_facts    jsonb
pending_field      text?
status             text
thread_id          text UNIQUE
resolved_at        timestamptz?
created_at         timestamptz
updated_at         timestamptz
```

Stores:

- Confirmed issue facts.
- Previous troubleshooting attempts.
- Pending clarification.
- Issue lifecycle and checkpoint identity.

Issue kinds:

- troubleshooting
- information
- action

Issue statuses:

- open
- waiting
- escalated
- resolved
- reopened
- cancelled

Do not create separate tables for facts or troubleshooting attempts.

### 7.3 conversation_turns

```text
id                 uuid PK
conversation_id    uuid FK → conversations.id
issue_id           uuid? FK → issues.id
request_id         text
route              text?
status             text
evidence_status    text?
response_snapshot  jsonb?
error_code         text?
claim_token        uuid?
lease_until        timestamptz?
finished_at        timestamptz?
created_at         timestamptz
updated_at         timestamptz
```

Constraints:

- Unique (conversation_id, request_id).
- Referenced issues must belong to the conversation.
- Only the current valid claim can finalize a turn.

Preserve existing turn status constraints and saved
response snapshots.

### 7.4 messages

```text
id                 uuid PK
turn_id            uuid FK → conversation_turns.id
speaker            text
body               text
ordinal            integer
created_at         timestamptz
```

Constraints:

- Speaker must be employee or assistant.
- Unique (turn_id, ordinal).
- Preserve message ordering and history.

### 7.5 citations

```text
id                 uuid PK
message_id         uuid FK → messages.id
ordinal            integer
source_kind        text
title              text
chunk_id           text?
source_url         text?
anchor             text?
page_number        integer?
content_hash       text?
created_at         timestamptz
```

Constraints:

- Unique (message_id, ordinal).
- Company citations require a chunk_id.
- Public citations require a source_url.
- Source references must match their source_kind.

Store source references rather than duplicate document passages.

## 8. Ticket Tables

### 8.1 tickets

```text
id                 uuid PK
issue_id           uuid FK → issues.id UNIQUE
reference          text UNIQUE
summary            text
category           text?
priority           text?
status             text
version            bigint
resolved_at        timestamptz?
created_at         timestamptz
updated_at         timestamptz
```

Ticket statuses:

- open
- in_progress
- waiting_for_employee
- pending_approval
- escalated
- resolved
- closed
- reopened
- cancelled

Constraints:

- One ticket per issue.
- Unique ticket reference.
- Validate permitted lifecycle transitions.
- Preserve history when reopening a ticket.

### 8.2 ticket_events

```text
id                 uuid PK
ticket_id          uuid FK → tickets.id
sequence_no        bigint
request_id         text
event_key          text
kind               text
status_after       text
summary            text?
action_id          uuid? FK → action_requests.action_id
created_at         timestamptz
```

Constraints:

- Unique (ticket_id, sequence_no).
- Unique (ticket_id, event_key).
- Referenced actions must belong to the same ticket.
- Event history is append-only.

Use ticket events for:

- Ticket creation and updates.
- Diagnostic observations.
- Approval, execution and verification history.
- Human handoff.
- Resolution confirmation.
- Reopening and cancellation.

Do not create separate handoff, ticket history or generic
business audit tables.

## 9. Request Idempotency

### 9.1 request_receipts

```text
employee_id        uuid FK → employees.id
operation          text
request_id         text
input_digest       text
state              text
resource_kind      text?
resource_id        uuid?
error_code         text?
created_at         timestamptz
updated_at         timestamptz
```

Primary key:

```text
(employee_id, operation, request_id)
```

An identical request reuses the original saved result.

Changed input using the same request identity is rejected.

## 10. Investigation Tables

### 10.1 investigations

```text
id                 uuid PK
ticket_id          uuid FK → tickets.id
episode_no         integer
limits             jsonb
calls_used         integer
retries_used       integer
failures           integer
elapsed_ms         bigint
created_at         timestamptz
ended_at           timestamptz?
```

Constraints:

- Unique (ticket_id, episode_no).
- Nonnegative counters.
- Preserve limits across retries and restarts.
- Close finished investigation episodes.

### 10.2 diagnostic_steps

```text
id                 uuid PK
investigation_id   uuid FK → investigations.id
step_key           text
check_name         text
target_ref         text
input_digest       text
outcome_code       text?
finding            jsonb?
observed_at        timestamptz?
```

Constraints:

- Unique (investigation_id, step_key).
- Observations must belong to the authorized investigation.
- Duplicate steps reuse saved observations where appropriate.

Store only necessary sanitized observations.

No device repair results, executable scripts or sandbox
artifacts are required.

## 11. Action Tables

### 11.1 action_requests

```text
action_id          uuid PK
issue_id           uuid FK → issues.id
ticket_id          uuid FK → tickets.id
requester_id       uuid FK → employees.id
account_id         uuid? FK → accounts.id
connection_ref     text?
target_ref         text?
origin_turn_id     uuid? FK → conversation_turns.id
thread_id          text UNIQUE
proposal_key       text
operation          text
arguments          jsonb
expected_outcome   text
policy_revision    text
schema_digest      text
authorization_mode text
reviewer_scope     text?
proposal_digest    text
status             text
expires_at         timestamptz
created_at         timestamptz
updated_at         timestamptz
```

Target types:

- Synthetic account using account_id.
- Approved MCP resource using connection_ref and target_ref.

Constraints:

- Exactly one valid target type.
- Unique (ticket_id, proposal_key).
- Ticket, issue and origin turn must agree.
- Synthetic account must belong to the requester.
- Material proposal details remain immutable after creation.

Action statuses:

- pending_approval
- pending_execution
- executing
- pending_verification
- verified
- no_op
- failed
- denied
- expired
- cancelled

Preserve existing database status literals.

### 11.2 approvals

```text
approval_id        uuid PK
action_id          uuid FK → action_requests.action_id UNIQUE
proposal_digest    text
reviewer_id        uuid FK → employees.id
decision           text
reason             text?
decided_at         timestamptz
```

Constraints:

- One terminal decision per proposal.
- Exact proposal digest match.
- Active independent reviewer.
- No self-approval.
- Immutable review history.

### 11.3 execution_claims

```text
action_id          uuid PK FK → action_requests.action_id
dispatch_key       text UNIQUE
proposal_digest    text
claimed_at         timestamptz
```

Commit the execution claim before dispatch.

An existing claim without a receipt represents a potentially
uncertain operation and must be reconciled.

### 11.4 action_executions

```text
execution_id       uuid PK
action_id          uuid FK → execution_claims.action_id UNIQUE
result             text
provider_ref       text?
locked_before      boolean?
locked_after       boolean?
error_code         text?
```

Result values:

- succeeded
- no_op
- failed

The locked_before and locked_after fields support the existing
synthetic account unlock demonstration.

For real external operations, retain the authorized provider
reference where available.

### 11.5 execution_verifications

```text
id                 uuid PK
execution_id       uuid FK → action_executions.execution_id
check_key          text
check_name         text
observed_at        timestamptz
result             text
evidence_ref       text?
```

Result values:

- passed
- failed
- unknown

Constraints:

- Unique (execution_id, check_key).
- Preserve independent verification history.
- Do not report successful resolution based only on approval
  or an execution receipt.

## 12. LangGraph Checkpoint Tables

Use the existing framework-managed private tables:

- checkpoint_migrations
- checkpoints
- checkpoint_blobs
- checkpoint_writes

Use AsyncPostgresSaver for checkpoint persistence.

- Keep issue and action threads server-owned.
- Enforce employee ownership.
- Preserve restricted runtime access.
- Do not implement custom checkpoint storage.
- Do not store credentials, connections or raw retrieved passages.

Checkpoint tables are not authoritative business records.

## 13. Knowledge Storage

### Supabase Storage

```text
documents/
└── {document_id}/
    ├── original_document
    └── publication.json
```

The publication.json marker records source eligibility.

Support:

- Manual document ingestion.
- Verified replacement.
- Withdrawal.
- Reconciliation.

### Pinecone

Retain separate dense and sparse indexes with shared chunk IDs.

Store:

- Chunk text.
- Dense or sparse embeddings.
- Document ID.
- Source metadata.
- Page or section references.
- Content hash.
- Ingestion signature.

Document eligibility must be verified before answering
and reopening citations.

No PostgreSQL document, revision or chunk tables are required.

## 14. Security and Access Control

Use the existing restricted it_support_backend role.

| Resource | Access Rule |
| --- | --- |
| Employee records | Authorized active identity |
| Conversations | Owning employee |
| Issues and messages | Through owned conversations |
| Citations | Through owned messages |
| Tickets and events | Through owned issues |
| Investigations | Through owned tickets |
| Action proposals | Owning employee or permitted reviewer |
| Approvals | Authorized independent reviewer |
| Execution records | Through authorized action ownership |
| Checkpoints | Owned issue or action thread |
| Knowledge storage | Authorized backend access |

Requirements:

- Preserve forced RLS where configured.
- Bind trusted employee identity on the server.
- Prevent foreign employee access.
- Prevent direct anonymous and authenticated role access
  to private application records.
- Prevent unauthorized action and approval updates.
- Preserve immutable approval and execution history.
- Keep credentials in environment settings.

## 15. Transaction and Recovery Rules

- Commit turn claims before model processing.
- Use short database transactions.
- Do not keep transactions open during external calls.
- Validate the active claim before response finalization.
- Commit independent approval before resuming an action.
- Claim execution before dispatch.
- Persist actual receipts and verification outcomes.
- Reconcile uncertain provider effects before retrying.
- Prevent duplicate tickets, observations and external effects.

## 16. Retired Database Responsibilities

| Table / Responsibility | Decision |
| --- | --- |
| devices | Retire active device inventory management |
| resolution_drafts | Retire automated knowledge draft creation |
| publication_reviews | Retire automated knowledge publication review |
| audit_events | Use existing ticket events and action records |
| documents | Do not use a duplicate SQL document catalog |
| document_revisions | Not required |
| document_chunks | Store searchable chunks in Pinecone |
| sandbox_runs | Not required |
| Repair scripts and artifacts | Not required |
| Separate LangMem tables | Deferred |
| External connector registry | Use trusted configuration |
| Separate publisher role and connection | Not required by active functionality |

Retain existing historical records and applied migrations.

Retire access to unused features only after checking callers,
dependencies and required security protections.

Do not drop existing tables or modify applied migration history
without separate approval.

## 17. Implementation Constraints

- Do not create additional tables unless an approved requirement
  cannot be satisfied using the existing schema.
- Preserve working migrations, data and constraints.
- Do not merge safety-critical records merely to reduce table count.
- Keep SQL migrations as the physical schema authority.
- Correct existing security defects through necessary forward changes.
- Remove obsolete runtime dependencies after caller verification.
- Do not require separate knowledge publisher credentials.
- Do not perform destructive database cleanup as part of simplification.

Migration reconciliation and verification are defined in PLAN.md.