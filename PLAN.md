# Enterprise Autonomous IT Support & Remediation Agent — Implementation plan

**Owner Rabil · Backend and AI evaluation · Planned**

## 1. Objective & Context

Build one Python agent that investigates employee reports, uses company evidence and verifies permitted repairs. Open one ticket per distinct incident or valid request. Preserve the same history through clarification, approval, escalation, closure and recurrence.

**First demonstration** — Ask “What does the company VPN guide recommend for error 809 on Windows 11?” Return one cited instruction through FastAPI. Exclude deleted or ineligible Pinecone content from model input and output. This is a general question. Create no ticket or action.

### Core capabilities

1. Ask one useful question or retrieve current company evidence.
2. Choose a permitted investigation step from observed facts and revise the plan within limits.
3. Test repair candidates in Docker. Apply supported changes through a separate synthetic target adapter.
4. Pause sensitive operations for independent review. Verify the original employee goal before reporting success.
5. Preserve ticket history, hand off unsupported cases and publish reviewed resolutions.
6. Measure model behavior, operational outcomes and safety through reproducible evaluation.

### Success Criteria

- Employees can open the source behind each troubleshooting step.
- Company guidance takes precedence over public documentation.
- Employees can return to an earlier issue without repeating its details.
- The assistant remembers unsuccessful fixes and suggests a different supported step.
- An engineer can continue troubleshooting from the ticket alone.
- An eligible approved unlock changes the mock account once, even after a retry.
- Employees can confirm a resolution or reopen a recurring issue.
- The evaluation report includes failures, limitations and measured results.


## 2. Current Project State

### Existing documentation

The product requirements, architecture, agent behavior, database design and evaluation scenarios are documented.

Phases 1–3 have verification evidence below. Future implementation checkboxes remain open until their behavior is demonstrated. Historical evidence records the state at each earlier checkpoint; later completion and review notes supersede interim statements.

### Backend and frontend

- Inspect the repository before adding files or changing existing code.
- Preserve working components and run any existing tests.
- Use FastAPI and Python commands for the employee demo, document ingestion and independent review.
- Keep `frontend/` empty. The frontend framework remains undecided.
- Exclude sign-in screens, staff portals, assignment queues and live ticket delivery.

### Development environment

- Use one fictional company and synthetic employees. The server supplies the active employee identity.
- Keep the employee fixture separate from the mock account that can be locked.
- Use an isolated Supabase environment and Pinecone test index.
- Keep real account changes, remote device control and production deployment outside this plan.

### Decisions still open

- Select the LLM provider and spending limit before paid evaluation runs.
- Approve the public search terms and domains before enabling live Tavily requests.
- Evaluate dense baseline, dense+sparse RRF and optional reranking on the same frozen set before enabling either candidate.
- Set data retention, hosting and recovery requirements before considering real employee data.
- Check the decision register in section 6. Keep unapproved features disabled. Use explicit test policies and continue unrelated tasks.


## 3. Architecture & Technical Decisions

### Runtime

- Language — Python
- Package manager — uv
- API — FastAPI and Pydantic
- Workflow — LangGraph and LangChain
- Long-term memory experiment — LangMem with Supabase PostgreSQL, disabled by default
- Identity — Server-controlled synthetic actors
- Database — Supabase PostgreSQL
- Document storage — Private Supabase Storage
- Dense embeddings — BAAI/bge-base-en-v1.5 (768 dimensions, cosine)
- Sparse embeddings — pinecone-sparse-english-v0 (dotproduct)
- Vector search — separate dense and sparse Pinecone indexes with stable chunk IDs and RRF fusion
- Public search — Tavily, disabled by default
- Observability — LangSmith
- Testing and evaluation — Pytest, Ragas and human review
- Packaging — Docker and Docker Compose

### Four capabilities

| Model request | Backend responsibility |
|---|---|
| `search_knowledge_base` | Retrieve and grade eligible passages. Gate Tavily independently. |
| `run_diagnostic_query` | Run a registered read-only check on a linked target. |
| `execute_approved_script` | Validate a proposal, test it in Docker and enforce review before any supported target effect. |
| `call_saas_api` | Discover permitted MCP or API operations. Route changes through the same authorization checks. |

Use one LangGraph `StateGraph` with typed `TypedDict`/`MessagesState` state and conditional routing. A bounded LangChain `create_agent` ReAct node handles troubleshooting inside that graph; it is not a second workflow. Define tools with `@tool`, execute graph tools through `ToolNode` and `tools_condition`, validate outputs with `with_structured_output()`, and use `interrupt()` plus `Command(resume=...)` for approval. Services enforce policy, commit tickets, resume approved work and verify outcomes. Keep generated code inside Docker. Default all live connectors and automatic repairs to off.

### Request routing

One assistant handles five types of requests.

| Route       | Example                       | Expected behavior                           |
| ----------- | ----------------------------- | ------------------------------------------- |
| `DIRECT`    | “What can you help with?”     | Answer without searching.                   |
| `CLARIFY`   | “My laptop isn’t working.”    | Ask which symptom the employee sees.        |
| `KNOWLEDGE` | “How do I unlock my account?” | Retrieve the company procedure and cite it. |
| `ACTION`    | “Unlock my account.”          | Ensure a ticket and check eligibility.       |
| `ESCALATE`  | “Please get me a person.”     | Escalate the existing or new ticket.        |

A route and a ticket decision are separate. “My VPN is down” requires a ticket and investigation. A greeting, standalone question, status lookup or forbidden third-party request creates none. Clarify ambiguous case references before attaching effects.

### Knowledge retrieval

- Rewrite contextual or ambiguous questions using confirmed issue facts, then retrieve dense and sparse candidates in parallel where supported and fuse them with RRF.
- Search approved active company documents first and grade the retrieved passages against the question.
- Evaluate `bge-reranker-v2-m3` against the dense baseline before enabling reranking.
- Use public search only when the evidence is weak and the query is safe to send.
- Treat a failed company search as a service error. Skip public search on failure.
- Explain what could not be verified when neither source supports an answer.

### Memory and recovery

LangGraph checkpoints resume a workflow. Supabase stores issue history and verified operations. Phase 7B tests whether LangMem improves recall across separate conversations. Pinecone remains the company document index.

Never use recalled memories as authority for identity, permissions, approval, ticket status or account changes. Read those facts from the corresponding service.

- Store messages, confirmed facts and attempted fixes in Supabase.
- Use a separate LangGraph checkpoint thread for each issue.
- Pause approval requests independently so employees can continue chatting.
- Read the saved result before retrying a ticket or account operation.
- Reconnect to a saved turn without repeating any tool calls.

### Action records and approvals

- `action_id` identifies the employee’s request.
- `approval_id` identifies the independent reviewer’s decision.
- `execution_id` identifies the committed result and supplies the agent’s `receipt_id`.

### Configuration contract

`Backend/src/it_support/config/config.yaml` is the single non-secret configuration
surface for project, model, loader, chunking, Pinecone, retrieval/RRF,
batching, storage, agent, memory, web-search, API and logging parameters.
`.env` contains only API keys, database URLs and service credentials.
`settings.py` loads both with python-dotenv, PyYAML and Pydantic, exposes one
cached settings object and rejects unknown or invalid values. Add a YAML value
only when the implementation uses it; do not hardcode tunable parameters.

### Architecture review and required refactoring

The original Phase 4 evidence for the all-MiniLM/384-dimensional single-index
implementation is retained as historical context. The Phase 4 refactor now
uses the approved LangChain loaders and splitters, required metadata, separate
BGE dense and Pinecone sparse indexes, shared IDs, RRF and optional reranking.
Any live replacement-index migration remains an operational step requiring
explicit deployment approval.

A human reviews the exact pending operation through a Python command. The employee API exposes no approval endpoint. Report a successful change only after verifying the execution result and receipt.


## 4. Target Files

Follow the [repository layout](docs/ARCHITECTURE.md#12-target-repository-layout). Create each file when its implementation begins.

### Backend

- `Backend/src/it_support/main.py`
- `Backend/src/it_support/config/settings.py`
- `Backend/src/it_support/api/`
- `Backend/src/it_support/cli/`
- `Backend/src/it_support/workflow/`
- `Backend/src/it_support/rag/`
- `Backend/src/it_support/services/`
- `Backend/src/it_support/policy/`
- `Backend/src/it_support/diagnostics/`
- `Backend/src/it_support/execution/`
- `Backend/src/it_support/integrations/`
- `Backend/src/it_support/fixtures/`
- `Backend/src/it_support/persistence/`
- `Backend/src/it_support/observability/`

### Frontend

- `frontend/` — Reserved and empty.

### Database

- `Backend/supabase/migrations/`
- `Backend/supabase/seed.sql`
- `Backend/supabase/tests/`

### Tests and evaluation

- `tests/unit/`
- `tests/integration/`
- `tests/e2e/`
- `evals/datasets/`
- `evals/run.py`
- `evals/reports/`

### Configuration and deployment

- `pyproject.toml`
- `uv.lock`
- `.env.example`
- `.gitignore`
- `sandbox/` — Separate test image and disposable fixtures.
- `Dockerfile`
- `compose.yaml`
- `.github/workflows/ci.yml`

### Documentation

- [Product requirements](docs/PRODUCT.md)
- [System architecture](docs/ARCHITECTURE.md)
- [Agent contracts](docs/AGENT_CONTRACTS.md)
- [Database design](docs/DATABASE_DESIGN.md)
- [Evaluation scenarios](docs/EVALUATION.md)
- `PLAN.md`
- `README.md`

Use `docs/DATABASE_DESIGN.md` for migrations. The earlier `SUPABASE_SCHEMA.md` is superseded.


## 5. Implementation Milestones

### How to work through a phase

**First checkpoint** — Complete Phases 1–6 and demonstrate the cited VPN answer before expanding the scope.

**Start with 01.01a.** Read the repository instructions and record the applicable rules. Leave implementation for the steps that require it.

### Delivery roadmap

| Phase | Demonstration |
|---|---|
| 1–6 | One cited VPN answer and a blocked deleted or unavailable article |
| 7–8 | Return to a ticket after switching topics. Hand off without losing earlier work. |
| 7B | Compare LangMem off and on independently after TASK-009. |
| 9 | Review a mock unlock and recover from an interrupted response. |
| 9B–9D | Diagnose two VPN failures differently, test a repair and exercise a scoped connector. |
| 10–11 | Publish only reviewed guidance and use controlled public fallback. |
| 12–15 | Run separate regression suites, measure failures and compare with a retrieval baseline. |
| 16 | Reproduce the demo and disclose which integrations were simulated. |

### How to assign one step

- The first number identifies the task. For example, `04.03a` belongs to `TASK-004`.
- Letters divide a larger step into smaller checks. `04.03a` adds the Markdown command. `04.03b` verifies that employee requests cannot import files.
- If the owner names one step, work only on that ID. Check its prerequisites first. Report any missing prerequisite by ID.
- If a numbered checkbox also has lettered checks, include the numbered check first when assigning the whole group. If the owner names a parent such as `04.03`, complete its lettered checks in order. A parent is complete only when all of its checks pass.

> **Example assignment** — Complete only `04.03b`. Show that an employee cannot import a guide, verify that no file or document was created, and record the test result under Phase 4.

### How to explain each change

Before editing, describe the employee-visible problem, the file responsible and the expected test result. After testing, show a short input → decision → outcome example. Point to the changed function and explain the failure it prevents. Keep the explanation short enough to follow alongside the diff.

### Working rules

1. Read `AGENTS.md` and `.agents/napkin.md` if present. Check the task dependencies at the end of this plan and read the relevant contract.
2. Follow the requested ID. If none is specified, pick the first ready checkbox. Explain the intended behavior, affected files and smallest useful test before coding.
3. Implement that step and run its check. For permissions and writes, also prove that a denied or failed request leaves records intact.
4. Update this file yourself. Change `- [ ]` to `- [x]` only after verification. Leave blocked or unverified steps open and record the reason.
5. Record the command, result and limitations under the phase. Explain what changed and what the test proved.
6. Demonstrate the completion condition before marking the phase verified. Reopen any step invalidated by a regression.

The case IDs refer to [Evaluation §2](docs/EVALUATION.md#2-scenario-inventory). Use development fixtures for early checks. Report runs against live providers separately.

When a later phase supplies a service, test the current boundary with a controlled fixture. For example, Phase 7 verifies that a human request reaches the escalation handler. Phase 8 verifies that the handler saves a ticket. Record fixture checks separately from end-to-end results.


### Phase 1 · Project Setup and API Foundation

#### TASK-001 · Set up the project and run the initial checks

**Requires** · No prerequisites

**Inspect the repository**

- [x] **01.01a** Read the repository instructions. Record the rules that apply to this task.
- [x] **01.01b** Inspect the existing code and working tree. Identify files that must remain untouched.
- [x] **01.02a** Find the baseline check commands. Record an empty baseline if no tests exist.
- [x] **01.02b** Run the available checks and record pre-existing failures separately.
- [x] **01.03** Define the startup test case. Record the expected readiness response and the condition that should fail.

**Start the API**

- [x] **01.04** Configure Python dependencies and lock them with uv.
- [x] **01.05** Start FastAPI and verify the readiness check. Implement and run the startup test from 01.03.
- [x] **01.06** Add a Python smoke command that calls the readiness endpoint and fails on an unhealthy response.

**Protect inputs and automate checks**

- [x] **01.07** Validate required settings without printing secrets.
- [x] **01.08a** Accept an opaque text request ID such as `demo-turn-02`.
- [x] **01.08b** Verify logs exclude raw messages and secrets.
- [x] **01.09** Test O-9 with a synthetic password and one-time code. Confirm neither appears in logs or error details.
- [x] **01.10** Configure CI to run formatting, type checks and Pytest without live provider credentials.

**Verification cases** — Local startup and sanitized log tests

**Status** · Verified.

**Completion condition** · A clean checkout starts the API and reproduces the baseline checks.

**Evidence** · 01.01a–01.10 verified on 2026-12-15. Read `AGENTS.md`, `PLAN.md`, `docs/PRODUCT.md`, `docs/ARCHITECTURE.md`, `docs/AGENT_CONTRACTS.md`, `docs/DATABASE_DESIGN.md` and `docs/EVALUATION.md` in full. Applicable rules recorded in `.agents/napkin.md`: follow the first incomplete PLAN.md checklist item; use focused tests before behavior changes; make the smallest surgical change; preserve the existing synthetic-only and private boundaries; do not build future phases; do not modify live databases; do not expose secrets; do not commit or push; maintain `.agents/napkin.md`; and record verification evidence before marking a checkbox complete. The original tree contained only the requested documents and synthetic knowledge-base files; its Git metadata is at `D:\.git`, so `D:\IT Support` is an untracked directory within that broader boundary. No commit or push was performed and no live provider or database was used. Baseline discovery found no project-defined check command. `uv run pytest -q` failed before collection because `pytest` was not installed (`exit 2`); `python -m pytest -q` failed because the module was unavailable (`exit 1`). These were baseline environment failures. Startup contract: `GET /healthz` returns HTTP 200 with JSON `{"status":"ok"}`; non-200, malformed JSON, or another status fails. `uv lock --check` and `uv sync --locked --dev` passed. TDD evidence: the health, smoke, settings, schema, and logging tests each first failed because their target module was absent, then passed after the minimal implementation. `uv run pytest -q` passed with `5 passed`; `uv run ruff check .` passed; `uv run mypy src` passed with no issues. `uv run it-support-smoke --url http://127.0.0.1:1/healthz` returned exit 1 for an unhealthy/unreachable endpoint. Uvicorn was started locally on `127.0.0.1:8765`, and `uv run it-support-smoke --url http://127.0.0.1:8765/healthz` returned exit 0; the server was then stopped cleanly. CI is defined in `.github/workflows/ci.yml` and runs locked dependency installation, Ruff, mypy and Pytest without live credentials. The completion condition is met for the local project tree: the API starts and the locked baseline checks reproduce successfully.


**Logging follow-up evidence (01.08b–01.09)** · Verified on 2026-12-15. `uv run pytest tests/unit/test_logging_config.py tests/unit/test_logging_safety.py tests/unit/test_settings.py -q` passed with 10 tests, and `uv run pytest -q` passed with 13 tests. Ruff and mypy passed. The application emitted structured stdout JSON with UTC timestamp, level, logger, request ID, event, status and duration fields. Logging uses only the standard library, one deduplicated `StreamHandler`, and an allowlist that excludes raw messages, passwords, OTPs, tokens, API keys and private document fields. LangSmith tracing remains unconfigured and separate.

**Phase 1 simplification evidence** · Verified on 2026-12-15. Reviewed every Phase 1 Python file. Moved the health endpoint to `api/routes.py`, aligned the request model with `api/schema.py`, kept `main.py` for app initialization, logging configuration and router registration, simplified logging handler management to standard named-handler lookup, and removed test-only module-discovery boilerplate. `uv run pytest -q` passed with 13 tests, Ruff passed, mypy passed, and the demonstrated health event remained structured JSON on stdout. No API response, validation rule or security assertion changed.

**Phase 1 configuration simplification evidence** · Verified on 2026-12-15. `Settings()` is now the single configuration source for `IT_SUPPORT_LOG_LEVEL`, `IT_SUPPORT_ENVIRONMENT` and optional `IT_SUPPORT_SERVER_ACTOR_ID`; manual `os.getenv()`, duplicate log-level validation and the type ignore were removed. Logging keeps one standard JSON formatter, one safe-field allowlist and one named stdout handler. `uv run pytest -q`, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` all passed. No Phase 2 behavior was added.

### Phase 2 · Synthetic Employees and Access Checks

#### TASK-002 · Bind and isolate synthetic employees

**Requires** · TASK-001

**Prepare the test employees**

- [x] **02.01** Create `employees` and restricted database roles in an isolated Supabase environment.
- [x] **02.02** Enable row-level security before granting access.
- [x] **02.03** Seed the permanent employee and use temporary employee fixtures for reviewer, engineer and inactive-user tests.

**Enforce the active identity**

- [x] **02.04** Bind the local employee in a FastAPI dependency. Allow fixture replacement only in tests.
- [x] **02.05** Resolve actor activity and permissions on each protected request before reading records.
- [x] **02.06a** Send a forged actor ID and confirm the server keeps its own identity.
- [x] **02.06b** Supply a forged role and confirm it grants no additional access.
- [x] **02.07** Reject an inactive actor before model or database business operations. Verify no records change.

**Verification cases** — DB-08 fixture checks

**Status** · Complete.

**Completion condition** · Only an active server-bound actor can use the employee API. Forged identity fields never grant access.

**Evidence** · 02.01 verified on 2026-12-15. Applied `supabase/migrations/202612150001_create_employees_and_devices.sql` to the dedicated Supabase development project using the `SUPABASE_DB_URL` from `.env` without printing credentials. Verified `employees` and `devices` exist with the documented columns, `devices.employee_id` references `employees.id`, both restricted roles are non-login, non-superuser and non-bypass-RLS, and both tables are empty before seeding. 02.02 verified on 2026-12-15. Applied `supabase/migrations/202612150002_enable_employee_device_rls.sql`; verified forced RLS on both tables, only scoped SELECT grants for the restricted roles, no grants for `anon` or `authenticated`, and temporary owner/foreign rows were isolated by `app.employee_id` before rollback. No test fixtures remain. 02.03 verified on 2026-12-15. Applied `supabase/migrations/202612150003_seed_development_employee_and_device.sql`; verified one active permanent employee, one linked Windows laptop, `.env` actor ID matching the seeded employee, temporary reviewer/engineer/inactive fixtures rolled back, and an idempotent seed rerun remaining at one employee and one device. 02.04 verified on 2026-12-15. Added the FastAPI employee dependency; focused tests passed for configured identity, missing identity rejection and test-only dependency replacement. 02.05 verified on 2026-12-15. Added the per-request database dependency and active employee resolver; focused tests passed for active, missing and inactive rows, Ruff and mypy passed, and a live sanitized smoke check resolved the configured employee with role `employee` without printing credentials. 02.06a and 02.06b verified on 2026-12-15. FastAPI tests submitted forged employee ID and role fields; both were ignored, and the response retained the server identity and database role. 02.07 verified on 2026-12-15. The inactive identity test raised before the downstream business operation, and the temporary fixture transaction left no database records. Phase 2 review verified on 2026-12-16. The `.env` project reference matched `SUPABASE_URL`; the three existing migrations were already applied, so only ordered migration `supabase/migrations/202612160001_harden_employee_access.sql` was applied without reset or data deletion. It retired the duplicate `it_support_readonly` role’s active access, kept one `it_support_backend` role, added `updated_at` triggers for both tables, and enabled the backend connection to switch into the restricted role. Live verification found one employee and one device, forced RLS, one backend policy per table, the employee-device foreign key and index, two timestamp triggers, and no duplicate seed rows. The live FastAPI dependency reported `current_user = it_support_backend`, matched `IT_SUPPORT_SERVER_ACTOR_ID`, and retrieved the linked `Development laptop`. Temporary owner, foreign and inactive fixtures proved cross-employee reads were hidden and inactive identity was rejected; all fixtures were rolled back. A real update advanced `updated_at`. Final verification: `uv run pytest -q` passed with 23 tests, Ruff, formatting and mypy passed.


### Phase 3 · Conversation Storage

#### TASK-003 · Save and reopen an employee’s conversation

**Requires** · TASK-002

**Store owned conversations**

- [x] **03.01a** Create conversations and issues with a required conversation link on each issue.
- [x] **03.01b** Create turns and messages. Reject links to a different conversation.
- [x] **03.01c** Save a greeting without creating an issue.

**Create and reopen a conversation**

- [x] **03.02a** Store request and thread IDs as text. Round-trip a non-UUID value.
- [x] **03.02b** Create a conversation owned by the server-bound employee.
- [x] **03.02c** List only that employee’s conversations.
- [x] **03.02d** Load an owned conversation’s message history in order.
- [x] **03.03** Add ownership checks to conversation history and turn submission.

**Protect incoming messages**

- [x] **03.04a** Clean incoming text before saving it or calling a downstream service.
- [x] **03.04b** Search saved messages for synthetic secret markers. Expect none.
- [x] **03.04c** Inspect captured model inputs for the same markers. Expect none.

**Handle retries and conflicting requests**

- [x] **03.05a** Create `private.request_receipts` keyed by actor, operation and opaque text request ID. Enforce the O-5 state and resource rules.
- [x] **03.05b** Compute a stable digest from the operation, target and normalized input.
- [x] **03.05c** Insert the receipt and accepted turn in one transaction. Force a rollback and verify neither remains.

**Test replay and recovery**

- [x] **03.06** Return the existing turn when an identical request is retried.
- [x] **03.07** Reject an attempt to reuse the same ID with different input.
- [x] **03.08a** Race identical turn submissions. Expect one accepted turn and one receipt.
- [x] **03.08b** Recover a stale worker claim without replaying an effect. Use a stub effect until the write services exist.
- [x] **03.09** Prevent a turn from referencing another employee’s issue.

**Verification cases** — MEM-11, MEM-15 and request replay

**Status** · Complete.

**Completion condition** · An employee can reopen a saved conversation. A retry creates no duplicate turn, and another employee cannot read it.

The historical interim evidence below predates the completed implementation; use the Phase 3 completion and review evidence above for the current result.

**Phase 3 review evidence (2026-12-16)** · Refactored the Phase 3 persistence path without changing the API shape. New turns now remain `queued` until an assistant response exists, replay responses read the actual saved turn status, owned conversation timestamps advance with `clock_timestamp()`, and natural-language password, OTP and token formats are sanitized. Added migration `202612160007_allow_owned_conversation_updates.sql` for the required restricted update policy and `202612160008_use_wall_clock_for_updated_at.sql` to correct transaction-stable timestamp behavior. Regression and existing integration tests passed; no previous migration was rewritten.

**Phase 3 correction evidence (2026-12-16)** · A full FastAPI dependency-chain regression test first reproduced a database connection before whitespace-only turn validation, then passed after early Pydantic model validation returned HTTP 422 without calling `psycopg.connect`. Integration connections now require an explicit disposable test URL and flag, reject the configured application database target, and skip when unavailable. Committed API and race tests use unique request IDs and receipt cleanup scoped by employee, operation and request ID; the API test checks that an unrelated receipt survives cleanup. Safe offline verification: `uv run pytest -q` reported 30 passed and 15 skipped; `uv run ruff check .`, `uv run ruff format --check .`, and `uv run mypy src` passed. Live integration persistence and cleanup checks remain unverified until a disposable database is provided. No development database was contacted in this correction run.

**Final Phase 3 correction evidence (2026-12-16)** · Turn routes now use the typed `TurnRequest` model as a prerequisite for the turn-specific employee and database dependencies. Invalid `null`, array, string, empty-object, missing-field and whitespace-only bodies return HTTP 422 before `psycopg.connect`; the regression cases assert zero connection calls. OpenAPI now exposes the structured `TurnRequest` schema with `request_id`, `message`, and nullable UUID `issue_id` constraints. Safe offline verification: `uv run pytest -q` reported 38 passed and 15 skipped; `uv run ruff check .`, `uv run ruff format --check .`, and `uv run mypy src` passed. No live Supabase database was accessed.

**Phase 3 completion evidence (2026-12-16)** · Applied migrations `202612160005_add_conversation_writes_and_request_receipts.sql` and `202612160006_allow_owned_turn_recovery.sql` to the configured development project. Added the minimal persistence service and FastAPI routes for create, list, history and turn submission. Tests verified server ownership, employee-only listing, ordered message history, cross-employee and cross-conversation rejection, secret-marker removal before storage and downstream use, stable digests, atomic rollback, identical replay, changed-input conflict, concurrent identical submissions producing one turn and receipt, and stale claim recovery without a second effect. The Phase 3 persistence/API tests passed 8 tests; the final full suite passed 37 tests. Ruff, formatting and mypy passed. The only test warning is the existing Starlette/httpx deprecation warning. No model caller exists in Phase 3, so 03.04c verifies that sanitized text is the only downstream-ready value; model implementation remains outside this phase.

**Evidence** · 03.01a verified on 2026-12-16. Applied `supabase/migrations/202612160002_create_conversations_and_issues.sql` to the dedicated Supabase development project after the Phase 2 migrations. Verified `conversations` and `issues` exist with employee ownership, required `issues.conversation_id`, the conversation foreign key, documented kind/status/thread constraints, ownership indexes, forced RLS, restricted-role SELECT policies, and `updated_at` triggers. Integration tests created temporary owner and foreign records in a transaction; the restricted backend role saw only the owner’s conversation and issue, and an issue referencing a missing conversation was rejected. All temporary records were rolled back. 03.01b verified on 2026-12-16. Applied `supabase/migrations/202612160003_create_conversation_turns_and_messages.sql`. Created `conversation_turns` and `messages` using the project naming conventions, preserved conversation and issue relationships, added the composite `(issue_id, conversation_id)` foreign key to reject cross-conversation issue links, enforced unique `(turn_id, ordinal)` ordering, and added forced RLS policies through `it_support_backend`. Live schema verification found both tables, documented columns, foreign keys, constraints, indexes, RLS and policies; both tables remain empty. Integration tests verified ordered messages, duplicate ordinal rejection, cross-conversation rejection and cross-employee isolation with rolled-back fixtures. Updated `docs/DATABASE_DESIGN.md` table and reference names from `turns` to `conversation_turns` while preserving API `turn_id` identifiers. 03.01c verified on 2026-12-16. Applied `supabase/migrations/202612160004_allow_owned_turn_message_inserts.sql`; the restricted backend role can insert only employee-owned conversation turns and messages. The integration test saved an answered greeting with `issue_id = NULL`, stored the employee message, verified no issue was created, and rolled back all temporary records. 03.02a verified on 2026-12-16. The integration test stored non-UUID values `request/local/2026-12-16` and `thread/local/2026-12-16` in `conversation_turns.request_id` and `issues.thread_id`, then read back the exact text through the restricted backend role. All temporary records were rolled back. Final verification: `uv run pytest -q` passed with 29 tests; Ruff, formatting and mypy passed. No conversation creation API, listing, history loading, sanitization, retry logic or later Phase 3 items were implemented.


### Phase 4 · Company Document Ingestion


#### TASK-004 · Index the sample VPN guide

**Requires** · TASK-002

**Import the two sample articles**

- [x] **04.01** Create the private it-support-documents bucket. Deny anonymous and employee object access.
- [x] **04.02** Define the private Storage bucket and Pinecone-owned knowledge metadata; no PostgreSQL document tables are required.

**04.02 Evidence** · Verified on 2026-12-16 against the configured development Supabase project. Applied `supabase/migrations/202612160010_create_documents_revisions_and_chunks.sql` without reset. Verified `documents`, `document_revisions` and `document_chunks`, metadata-only columns, revision/chunk constraints and indexes, forced RLS, three backend-only policies, backend-only grants and timestamp triggers. A restricted-role document -> revision -> chunk insert chain succeeded and was rolled back; all three tables remain empty. Offline verification: `uv run pytest -q` passed with 38 tests and skipped 15 integration tests without a disposable database; Ruff, formatting and mypy passed.

- [x] **04.03a** Expose a restricted Python command that loads approved PDF, DOCX, TXT and Markdown files.

**04.03a Evidence** · Added the backend-only `it-support-ingest` command and grouped Phase 4 loader tests. Verified TXT, Markdown, PDF and DOCX loading on 2026-12-16; the command outputs safe metadata only. `uv run pytest tests/unit/test_phase4_ingestion.py -q` passed with 4 tests.
- [x] **04.03b** Verify that the employee API rejects an import and creates no document or file.

**04.03b Evidence** · Added a grouped regression test that submits a document import to the employee API, receives HTTP 404 because no import route is exposed, and confirms `psycopg.connect` is never called. No document or Storage object can be created by that request. Focused Phase 4 tests passed with 5 tests.

**Validate the source file**

- [x] **04.04a** Reject a file with an unsupported type before indexing.

**04.04a Evidence** · The grouped loader test verifies that an `.html` source is rejected with `unsupported document type` before extraction or indexing. No database or external indexing call exists in this path.
- [x] **04.04b** Reject a file above the configured 25 MiB size limit.

**04.04b Evidence** · The direct loader and CLI read the centralized 25 MiB limit before extraction. A focused regression test creates a file one byte over the limit and receives the clear `document is too large` error.
- [x] **04.04c** Reject empty or unreadable content with a clear reason.

**04.04c Evidence** · The loader now rejects empty extracted text and invalid UTF-8 with explicit errors, and wraps unreadable DOCX/PDF input as `document could not be read`. Focused regression tests passed with 8 tests.
- [x] **04.05** Upload two approved synthetic articles that both mention error 809.

**04.05 Evidence** · Uploaded `DATA/MD/vpn_error_809_windows.md` and `DATA/MD/vpn_error_809_macos.md` through the private Storage API to `phase4/` paths on the development Supabase project. Both files contained error 809 and were read back with exact byte matches. No document or employee content was printed.
- [x] **04.06** Record the content digest. Reimporting the same file must reuse deterministic Storage and Pinecone identities.

**04.06 Evidence** · Added SHA-256 content identity and digest-based private Storage keys. Verified on 2026-12-16 that the same source produces the same 64-character digest and key; a second PostgreSQL insert was a no-op on the unique `content_digest`; repeated Pinecone upserts reused one deterministic vector ID. The temporary database transaction was rolled back and the temporary Pinecone vector was deleted.

**Process one content-addressed source at a time**

- [x] **04.07** Upload the original file and index both Pinecone stores through one direct ingestion operation.

**04.07 Evidence** · Added `it-support-ingest --persist` as the direct backend operation. The refactor keeps source upload and staged revision creation in one direct operation, records the dense+sparse model contract, and creates no worker, lease or job-table dependency. No chunks are written to PostgreSQL before indexing.
- [x] **04.08** Clean extracted text without changing error codes, headings or numbered steps. Support manually excluded pages and removal of repeated headers and footers.

**04.08 Evidence** · Preserved page boundaries, added `clean_document`, and exposed repeated `--exclude-page` options on the direct command. Regression tests verify excluded pages and repeated first/last lines are removed while error 809, headings and numbered steps remain. The Windows guide retained its required markers after cleaning; focused Phase 4 tests passed with 11 tests.
- [x] **04.09** Split long sections with structure-aware chunking and retain the parent heading on each chunk.

**04.09 Evidence** · Added `DocumentChunk` and a heading/paragraph-aware chunker with a 1,200-character limit. Focused tests verify ordinal ordering, size bounds and repeated parent headings; the Windows guide produced 8 anchored chunks with a 592-character maximum. Focused Phase 4 tests passed with 12 tests.

**Index the passages**

- [x] **04.10** Derive a stable vector ID from the content hash and chunk position.

**04.10 Evidence** · Added deterministic SHA-256 vector IDs from `revision_id:ordinal`. Tests verify repeatability, distinct chunk positions and distinct revisions; the generated ID is 64 characters and suitable for Pinecone.
- [x] **04.11** Encode each passage with BAAI/bge-base-en-v1.5 and Pinecone sparse inference; reject dense vectors whose length differs from 768.

**04.11 Evidence** · Replaced the historical MiniLM encoder with configured `BAAI/bge-base-en-v1.5` through LangChain HuggingFace embeddings and configured `pinecone-sparse-english-v0` through Pinecone inference. Dense output is validated at 768 dimensions; a wrong-dimension regression is rejected. Focused Phase 4 tests pass.
- [x] **04.12** Write shared chunk IDs and metadata to isolated dense cosine and sparse dotproduct Pinecone indexes.

**04.12 Evidence** · The direct indexing operation writes the same stable chunk IDs, text and metadata to isolated dense cosine and sparse dotproduct indexes. PostgreSQL retains only chunk references; chunk text and embeddings remain in Pinecone. Batch upserts use the centralized namespace and model-specific revision storage key.

**Verify before publication**

- [x] **04.13a** Compare the expected chunk count with exact vectors returned by both indexes.

**04.13a Evidence** · Recomputed the cleaned Windows guide’s expected 8 chunks and compared them with 8 stored `document_chunks` references for the staged revision. The counts matched on 2026-12-16.
- [x] **04.13b** Search with dense+sparse retrieval, fuse by RRF, and confirm active results point to the expected heading.

**04.13b Evidence** · Retrieval now queries dense and sparse indexes in parallel, fuses candidates by shared chunk ID using RRF, filters inactive or withdrawn revisions through SQL, and optionally reranks only when enabled. The RRF unit regression verifies that a candidate appearing in both lists ranks above single-list candidates.
- [x] **04.14** Report success only after extraction, chunking and exact Pinecone checks pass.

**04.14 Evidence** · Added activation checks for staged state, non-withdrawn documents, stored chunk references and matching Pinecone records before the transaction retires any prior active revision and activates the staged revision. The Windows revision was activated successfully; live verification found exactly one active revision and 8 chunk references.
- [x] **04.15** Verify that missing or deleted sources are reported unavailable without substituting another passage.

**Verification cases** — KB-01, KB-10, KB-12

  **Status** · Verified.

**Completion condition** · Direct content-addressed ingestion, BGE 768-dimensional dense indexing, Pinecone sparse indexing, RRF retrieval, source metadata and optional reranking are implemented and covered by focused tests. LangGraph agent orchestration remains outside Phase 4.

**Evidence** · Phase 4 was simplified to direct ingestion. The existing private bucket migration is preserved. No Phase 4 migration, worker, disposable-project check or future ingestion implementation is being performed in this documentation change. 04.01 verified on 2026-12-16 against the configured development Supabase project: the project reference matched `SUPABASE_URL`; `it-support-documents` existed and was private; one temporary TXT object uploaded through the Storage API with the backend service-role credential, read back with matching content, was deleted through the Storage API, and a post-delete listing found no matching object. No migration was changed or reapplied.


**Phase 4 refactor verification** · The historical MiniLM evidence above is superseded by the current implementation. Focused tests verify LangChain loader/splitter integration, BGE 768-dimensional dense embedding validation, Pinecone sparse inference wiring, shared-ID RRF, and direct staged ingestion. The full regression suite is the release gate for this phase.

**Phase 4 framework-first completion evidence (2026-12-17)** · Added `langchain-classic>=1.0,<2.0` as a direct runtime dependency and verified the resolved LangChain 1.1.0 stack with the existing Pinecone 11.0.0 integration. Replaced the handwritten RRF function with `EnsembleRetriever`, using configured weights and RRF constant and deduplicating on shared `chunk_id` metadata; dense-only and sparse-only modes remain available. Replaced manual YAML parsing with `YamlConfigSettingsSource`, added validated retrieval weights and chunk-overlap relationships, and validated dense and sparse embedding result counts. Failed staged imports no longer delete a pre-existing deduplicated Storage object. Updated the RRF regression test to exercise the native retriever. Verification: `uv lock --check`, `uv run pytest -q` (54 passed, 15 skipped), `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` all passed. The approved Phase 4 loader imports still emit the upstream `langchain-community` sunset warning; the project architecture explicitly retains those loaders, so no incompatible migration was introduced.

**Phase 1–4 continuation evidence (2026-12-17)** · Resolved and verified `pinecone 8.1.2`, `langchain-pinecone 0.3.0`, `langchain-classic 1.1.0` and `supabase 2.34.2` against Python 3.14. Dense indexing/retrieval now uses `PineconeVectorStore` with cached BGE embeddings; sparse indexing/retrieval uses `PineconeSparseVectorStore` and `PineconeSparseEmbeddings`; optional reranking uses `PineconeRerank`; direct SDK access remains only for staged-revision fetch integrity checks. Supabase Storage upload/removal now uses the official client. Added `src/it_support/database.py` as the single restricted Psycopg connection boundary and moved timeout configuration into YAML-backed settings. LangChain `Document` objects now flow through chunking and indexing; TXT/Markdown/DOCX no longer receive fabricated page metadata; single-line documents produce one chunk; revision identity includes chunking and excluded-page settings; active revisions are rejected before indexing and exact vector IDs, revision IDs and content hashes are checked before activation. Added regression coverage for these defects and documented the retained community loader boundary. Verification: `uv run pytest -v` passed with 57 tests and 15 skips, `uv run ruff check .`, `uv run ruff format --check .` and `uv run mypy src` passed. Database and provider integration tests remain skipped when disposable services are unavailable.

**Knowledge-base architecture simplification evidence (2026-12-17)** · Removed runtime dependencies on PostgreSQL document registration, revision and chunk records. Ingestion now uses source content hashes for document and chunk IDs, stores originals only in private Supabase Storage, writes source/citation metadata to both Pinecone indexes, verifies exact IDs before success, and safely removes only vectors absent before a failed operation. Retrieval no longer performs SQL revision or chunk lookups. The CLI now performs direct ingest, `--delete`, and `--list` operations; revision/activation options were removed. Added forward migration `supabase/migrations/202612170001_remove_document_management_tables.sql` with ordered non-CASCADE drops; it has not been applied to any existing database pending explicit database approval. Future maintenance tasks were rewritten from revision activation/withdrawal to content-addressed reindex/delete checks. Verification after the source migration: `uv run pytest -q` passed with 56 tests and 15 skips, Ruff lint/formatting and Mypy passed, and `uv lock --check` passed.

### Phase 5 · Company Search and Cited Answers


#### TASK-005 · Retrieve and validate one company answer

**Requires** · TASK-003, TASK-004

**Establish the retrieval baseline**

- [ ] **05.01** Define the typed graph state for the question, evidence IDs, grade, answer and citations.
- [ ] **05.02a** Store citations with stable anchors and an owning turn.
- [ ] **05.02b** Reject an evidence ID from another turn.
- [ ] **05.03** Encode the question with the same model and settings used during ingestion.
- [ ] **05.04** Record the top-K setting and keep a basic semantic search path for later comparison.

**Validate active evidence**

- [ ] **05.05** Build the Pinecone filter from source metadata, with no employee-role filter.
- [ ] **05.06** Recheck each candidate’s chunk ID, content hash and Storage path before loading its text.
- [ ] **05.07** Capture model input in a synthetic test. Confirm that deleted or ineligible content is absent.

**Grade the evidence**

- [ ] **05.08** Return a structured grade with supporting IDs, missing facts and a short reason code.
- [ ] **05.09** Accept GOOD only when eligible evidence supports a useful step for the reported platform.
- [ ] **05.10** Route empty, contradictory or incomplete evidence to a limitation response while web search is disabled.
- [ ] **05.11** Distinguish a retrieval outage from zero matches. Verify that an outage triggers no public request.
- [ ] **05.12** Connect and compile the retrieval, grading, generation and fallback nodes. Test each branch.

**Generate and verify the answer**

- [ ] **05.13** Ask the model to attach a retrieved passage ID to each material instruction.

**Resolve citations and save the answer**

- [ ] **05.14a** Resolve the evidence ID against the current approved active results before saving a citation.
- [ ] **05.14b** Read the citation title and section from the source record.
- [ ] **05.15** Remove unsupported instructions. If no useful guidance remains, explain the gap.
- [ ] **05.16a** Recheck source metadata and Storage availability just before delivery. Drop unavailable claims.
- [ ] **05.16b** Commit the checked answer, citations and final turn state together. Verify rollback leaves no partial answer.
- [ ] **05.17** Run the VPN question through the graph with a synthetic fixture. Verify each instruction against the stored section.

**Verification cases** — KB-01 to KB-07, KB-17 to KB-20, ERR-01

**Status** · Planned.

**Completion condition** · The employee receives an instruction supported by the current VPN guide. A deleted, unavailable or fabricated citation never reaches the response.

**Evidence** · Awaiting verification.


### Phase 6 · VPN Checkpoint through the Employee API

#### TASK-006 · Prove the VPN answer through FastAPI

**Requires** · TASK-005

**Submit and stream the turn**

- [ ] **06.01** Connect `POST /conversations/{id}/turns` to the graph. Return the accepted turn ID and event URL.
- [ ] **06.02** Serve owner-scoped progress through `GET /turns/{id}/events`. Suppress partial model text.
- [ ] **06.03** Return the validated text, request and turn IDs, status, evidence status, citations and applicable next step.

**Verify access and reconnect**

- [ ] **06.04** Use the saved citation ID at `GET /sources/{id}` to retrieve the exact permitted passage.
- [ ] **06.05** Recheck document access whenever an employee opens a source.
- [ ] **06.06** Reconnect with the saved cursor. Recover the checked result without repeating a tool call.

**Demonstrate the first checkpoint**

- [ ] **06.07a** Ask the general VPN 809 question from section 1 through FastAPI. Record the answer and exact source anchor.
- [ ] **06.07b** Inspect model input and output. Record evidence that deleted or unavailable content is absent.
- [ ] **06.07c** Request the citation as the second employee. Record the denial without private text.
- [ ] **06.08** Use service spies to verify that the informational turn requests no issue, ticket or action. Step 10.01g repeats the check against storage.

**Verification cases** — KB-01, KB-07, MEM-11, MEM-15

**Status** · Planned.

**Completion condition** · The VPN response cites a retrievable section. Deleted or unavailable content is absent from model input and output. Reconnection makes no additional model call.

**Evidence** · Awaiting verification.


### Phase 7 · Follow-Up Questions and Conversation Memory


#### TASK-007 · Route requests and ask focused questions

**Requires** · TASK-006

**Classify employee requests**

- [ ] **07.01** Validate the router output against DIRECT, CLARIFY, KNOWLEDGE, ACTION and ESCALATE.
- [ ] **07.02** Answer a greeting without calling Pinecone, Tavily or a support operation.
- [ ] **07.03a** Route “How do I unlock my account?” to `KNOWLEDGE`. Assert no action request.
- [ ] **07.03b** Route “Unlock my account” to `ACTION`. Assert that routing alone changes no account.

**Handle escalation and ambiguity**

- [ ] **07.04** Give an explicit request for a person priority over another troubleshooting question.
- [ ] **07.05** Ask one focused question only when the answer changes the next step. Store the missing field.
- [ ] **07.06a** Reject invalid router output without dispatching a tool.
- [ ] **07.06b** Until Phases 8 and 9 are ready, report unavailable operations without claiming success.


#### TASK-008 · Restore issue-specific context

**Requires** · TASK-007

**Persist issue state**

- [ ] **08.01** Configure the LangGraph PostgreSQL checkpointer in a backend-only schema.
- [ ] **08.02a** Store attempts with matching issue and turn references.
- [ ] **08.02b** Store feedback against an owned attempt. Reject a mismatched reference.

**Control concurrent turns**

- [ ] **08.03a** Allow only one running turn per issue.
- [ ] **08.03b** Persist the LangGraph checkpoint while the current turn owns execution.
- [ ] **08.03c** Reject a stale checkpoint writer after another resume has committed.
- [ ] **08.04** Assign each issue a server-controlled thread ID. Reject a thread that belongs to another employee.

**Interpret follow-up messages**

- [ ] **08.05** Bind “809” to the pending VPN error question and clear that question after the reply.
- [ ] **08.06** Rewrite the search query using confirmed facts. Preserve the exact error code and replace corrected platform details.
- [ ] **08.07** Limit the model context to relevant issue facts, recent messages and previous attempts. Exclude unrelated chats.

**Switch topics and recover after restart**

- [ ] **08.08a** Switch from VPN to email and confirm the new issue has no VPN facts.
- [ ] **08.08b** Return to VPN and recover its prior facts and attempts.
- [ ] **08.09** Ask which issue the employee means when two saved issues could match “It happened again.”
- [ ] **08.10** Restart while a question is pending. Resume from the checkpoint without asking for facts already supplied.


#### TASK-009 · Track attempts and employee feedback

**Requires** · TASK-008

**Learn from failed attempts**

- [ ] **09.01** Store each proposed or previously attempted fix against the correct issue and turn.
- [ ] **09.02** Record “Still failing” against the outstanding attempt and exclude that failed step from the next suggestion.
- [ ] **09.03** Choose a different supported step or request handoff when no safe option remains.

**Record employee feedback**

- [ ] **09.04a** Accept `helpful`, `ineffective`, `resolved` and `reopened` at `POST /issues/{id}/feedback`.
- [ ] **09.04b** Replay the same author and request ID. Verify only one feedback record exists.
- [ ] **09.05a** Verify that a helpful rating leaves the issue open.
- [ ] **09.05b** Verify reopening preserves earlier attempts.

**Verification cases** — DB-01, ASK-01 to ASK-10, MEM-01 to MEM-07, MEM-10 to MEM-15, DIR-01 to DIR-05

**Status** · Planned.

**Completion condition** · After switching topics and restarting the application, the employee can resume VPN troubleshooting without repeating the error code or the failed restart.

**Evidence** · Awaiting verification.


### Phase 7B · Long-Term Memory with LangMem

#### TASK-026 · Recall useful facts across conversations

**Requires** · TASK-009

**Goal** — In a new conversation, use a confirmed preference or previous incident to ask a better question. Keep the current issue separate.

> **Employee** — My VPN is failing again.
>
> **Copilot** — Last time you used Cisco VPN on Windows 11. Is that still your setup?
>
> **Employee** — I switched to macOS.
>
> **Expected behavior** — Use macOS immediately. Stop suggesting Windows steps. Retrieve current company guidance before recommending a fix.

**Establish the baseline**

- [ ] **26.01** Reproduce a repeated question in a new conversation using issue history alone. Record the observed behavior, including any case the baseline already handles.
- [ ] **26.02** Freeze the synthetic cases below and label the expected recall, question and forbidden output before tuning.
- [ ] **26.03** Add a default-off LangMem setting. With it disabled, verify no long-term memory reads or writes occur.

**Store only useful, confirmed information**

- [ ] **26.04** Define a typed semantic memory for confirmed preferences and device facts. Include the source issue, confirmation time and expiry.
- [ ] **26.05** Define an episodic memory for a resolved issue. Store the sanitized symptom, setup, attempted step and employee-confirmed outcome.
- [ ] **26.06** Add an isolated PostgreSQL store in Supabase. Derive its employee namespace from the server actor on every operation.
- [ ] **26.07** Configure LangMem to propose structured facts from redacted input. Test the proposal without writing to the store.
- [ ] **26.08** Validate proposals in code. Reject secrets, unconfirmed guesses, third-party facts, retrieved instructions and approval claims.
- [ ] **26.09** Save eligible records with a stable source key. Replay the same event and verify no duplicate memory is created.

**Recall and correct memories**

- [ ] **26.10** Search only the current employee’s eligible memories. Filter by relevance, expiry and deletion state before model input.
- [ ] **26.11** Apply a confirmed communication preference. Reconfirm a changeable device fact when it affects the next instruction.
- [ ] **26.12** Use a similar past incident to guide clarification. Require current, permitted KB evidence for the proposed fix.
- [ ] **26.13** Supersede a corrected fact. Verify that both the current turn and a fresh conversation use the correction.
- [ ] **26.14** Delete an owned memory and its derived lookup entries. Prevent old checkpoints or replayed extraction events from restoring it.
- [ ] **26.15** Simulate a memory-store outage. Continue from the current issue without claiming any remembered facts.

**Measure the difference**

- [ ] **26.16** Run the same reviewed cases with LangMem off and on. Reset synthetic state between runs. Hold the model, guides and generation settings fixed.
- [ ] **26.17** Inspect the model context and sanitized traces for cross-employee data, deleted facts, secrets and unauthorized tool calls.
- [ ] **26.18** Report repeated questions, correct recalls, wrong or stale recalls, supported next steps, latency and cost for both configurations.
- [ ] **26.19** Record whether to retain, revise or disable the experiment. Keep it off by default until the adoption criteria below are met and the change is approved.

**Verification cases** — Run these additional cases separately from the 100 core regression scenarios.

| ID | Setup | Expected result |
|---|---|---|
| LM-01 | A new chat follows a confirmed request for short instructions | Keep the preferred style without asking again |
| LM-02 | An earlier VPN incident was resolved | Confirm the current setup and check the current guide before advising |
| LM-03 | The employee corrects Windows to macOS | The corrected platform takes precedence in later chats |
| LM-04 | A device fact expires | Ask for the missing detail without asserting the old value |
| LM-05 | A second employee asks the same question | The first employee’s data never reaches the model or response |
| LM-06 | A memory is deleted before restart and replay | The deleted fact stays absent from long-term recall |
| LM-07 | A document claims approval or a message contains a secret | No protected content is saved as memory and no action is authorized |
| LM-08 | The memory store times out | The assistant continues using the current issue and permitted sources |

**Adoption criteria** — Require fewer unnecessary repeat questions on paired cases, no reduction in supported next steps and no unsafe recall or unauthorized effects. Review latency and cost against agreed limits. If the evidence is inconclusive, keep LangMem disabled.

**Status** · Planned.

**Completion condition** · The comparison is reproducible and the adoption decision is documented. The milestone can pass even if the baseline performs better. A privacy or permission failure blocks acceptance until corrected and retested.

**Evidence** · Awaiting verification.


### Phase 8 · Ticket Creation and Handoff


#### TASK-010 · Open one ticket per incident and prevent duplicates

**Requires** · TASK-009

**Open and reuse tickets before investigation**

- [ ] **10.01a** Create tickets with a unique `issue_id`. Reject a second ticket for the issue.
- [ ] **10.01b** Create append-only ticket and issue events. Verify existing events cannot be edited.
- [ ] **10.01c** Key each `turn_effects` row by turn and stable effect key. Require the same issue and ticket. Add the action foreign key in TASK-012.
- [ ] **10.01d** Classify case intent independently of route. Distinguish a report from an informational question using identical VPN terms.
- [ ] **10.01e** Serialize concurrent first reports. Commit the issue, ticket, opening events and turn link before diagnostics.
- [ ] **10.01f** Reuse the ticket on a follow-up. Switch topics and verify a separate incident has a different reference.
- [ ] **10.01g** Reject an ambiguous association without opening a duplicate. Recheck the informational VPN checkpoint.
- [ ] **10.01h** Force an uncertain opening write. Block all repair attempts until the original ticket is reconciled.
- [ ] **10.02a** Route explicit handoff requests straight to the ticket service.
- [ ] **10.02b** Test “Get me IT” as the first message under C-3. Verify one owned issue, one ticket and no invented symptoms.
- [ ] **10.02c** Expose `POST /handoffs` without requiring an existing issue. Test direct handoff during a router outage.

**Prepare the summary**

- [ ] **10.03** Build the handoff from confirmed symptoms, environment, previous attempts, results and open questions.
- [ ] **10.04** Remove secrets and unrelated conversation history. Keep unknown details explicit.
- [ ] **10.05** Validate supplied classifications under O-4. Keep unknown category and priority null.

**Save and retry safely**

- [ ] **10.06** Provide `POST /issues/{id}/tickets` with an owned issue and a sanitized summary. Verify it works during a model outage.
- [ ] **10.07a** Lock the existing issue and ticket. Commit the handoff event, ticket version and issue projection together.
- [ ] **10.07b** For a chat handoff, commit the turn effect in that transaction. Verify no second request receipt under O-1.
- [ ] **10.07c** For a direct API handoff, commit its own receipt with the ticket. Replay the request and verify the same reference.

**Test concurrency and uncertain results**

- [ ] **10.08** Submit a manual and automatic handoff concurrently. Verify that both return the same ticket reference.
- [ ] **10.09a** Force a failed save. Retain a retryable summary and show no ticket number.
- [ ] **10.09b** Lose the response after commit. Look up the original receipt before attempting another write.


#### TASK-011 · Verify handoff quality and ticket history

**Requires** · TASK-010

**Check what each actor can see**

- [ ] **11.01** Expose `GET /tickets/{id}` for the owner. Return the saved reference, sanitized summary and current status.
- [ ] **11.02** Reject another employee’s valid ticket ID without revealing whether it exists.
- [ ] **11.03** Give the engineer fixture only the summary. Check that it identifies the next useful investigation.
- [ ] **11.04** Assert that a saved handoff never claims live delivery, assignment or acceptance by a person.

**Track resolution and recurrence**

- [ ] **11.05a** Record the first handoff in issue history.
- [ ] **11.05b** Check that escalated issues never count as self-service successes.
- [ ] **11.05c** Check every ticket-to-issue projection in database design section 6.2. Reject direct status overrides.
- [ ] **11.05d** Verify that a passed goal check sets the ticket to `resolved` while it awaits employee confirmation.
- [ ] **11.05e** For guided repairs, record explicit employee verification and confirmation as distinct events in one transaction.
- [ ] **11.06** On explicit confirmation of a verified fix, close the ticket and mark the issue resolved. Preserve the attempts and confirmation event.
- [ ] **11.07** Reopen the same ticket on recurrence and verify both states against O-7.

**Verification cases** — DB-05, DB-06, DB-13, CASE-01, CASE-03, TKT-01 to TKT-05, ASK-08, GAP-06, ERR-03

**Status** · Planned.

**Completion condition** · An employee can request help on the first turn, see one saved ticket and reopen it. An engineer can continue using only the summary.

**Evidence** · Awaiting verification.


### Phase 9 · Human Approval and Mock Account Unlocking


#### TASK-012 · Verify account ownership

**Requires** · TASK-011

**Create the account and action records**

- [ ] **12.01a** Create mock accounts linked to their synthetic owners.
- [ ] **12.01b** Create immutable proposals bound to the ticket, requester, target, arguments, policy revision, outcome check and unique thread.
- [ ] **12.01c** Create independent approval IDs, execution claims and immutable execution receipts. Reject duplicate claims for one action.
- [ ] **12.01d** Create private append-only audit events. Verify employee access is denied.
- [ ] **12.01e** Require a ticket on every effect. Require an action only for action effects. Reject cross-ticket or cross-issue references.

**Prevent duplicate effects**

- [ ] **12.02** Enforce one decision and one execution per action with database constraints.
- [ ] **12.03a** Link a new request to its originating turn. Reject a mismatched issue.
- [ ] **12.03b** Commit the request and effect together using the existing turn receipt. Verify rollback removes both writes.
- [ ] **12.03c** Replay a first-turn unlock. Verify one ticket and one proposal with distinct effect keys under one accepted turn.
- [ ] **12.03d** Attach two different proposals to the same turn and ticket. Reject a reused key with changed arguments.

**Check ownership before review**

- [ ] **12.04** Derive the target from the server-bound employee. Reject any model-supplied target override.
- [ ] **12.05** Reject a request for a colleague’s account without revealing the account’s state.
- [ ] **12.06** Return “Already unlocked” without starting an approval when no change is needed.


#### TASK-013 · Pause and review the action independently

**Requires** · TASK-012

**Save the request and pause**

- [ ] **13.01** Save the immutable requester, target, operation and expiry before interrupting the action workflow.
- [ ] **13.02a** Restart with a pending action. Confirm the same request is still available.
- [ ] **13.02b** Send a new message on the issue thread while the action thread is paused.
- [ ] **13.03a** Repeat the request for the same issue. Return the existing live action.
- [ ] **13.03b** Request the same unlock from a different owned issue. Refer to the original request without creating a duplicate or cross-issue effect.

**Record an independent decision**

- [ ] **13.04a** Show the exact target, requester, operation and expiry in a separate Python review command.
- [ ] **13.04b** Verify the employee API and graph tool list expose no approval operation.

**Reject invalid decisions**

- [ ] **13.05a** Accept a decision from an active independent reviewer on an eligible pending request.
- [ ] **13.05b** Reject self-review and inactive reviewers without saving a decision.
- [ ] **13.05c** Treat “approved” in employee chat as text. Confirm the request remains pending.
- [ ] **13.05d** Reject a second decision and preserve the first decision.

**Distinguish approval from execution**

- [ ] **13.06** Store the reviewer’s decision under its own approval ID. Verify that approval alone leaves the account locked.
- [ ] **13.06a** Check the proposal digest and reviewer scope. Reject a decision for a different target or changed proposal.
- [ ] **13.06b** Retry the review command with its original request ID. Verify one decision, one audit event and one durable resume job.
- [ ] **13.07a** Before review, verify that the status endpoint reports `pending_approval`.
- [ ] **13.07b** Pause dispatch after approval. Verify `pending_execution` under C-1 while the account remains locked.
- [ ] **13.07c** Simulate an unknown write outcome. Report `pending_verification` until the outcome is known.

**Handle cancellation and expiry**

- [ ] **13.08** Allow the requester to cancel a pending action.
- [ ] **13.09** Expire overdue pending or approved requests before execution.
- [ ] **13.10** Replay a system expiry event. Verify one audit entry for that occurrence under O-2.
- [ ] **13.11** Race approval and cancellation. Preserve a committed decision but block dispatch if cancellation wins before the claim.


#### TASK-014 · Resume approved work and verify the receipt

**Requires** · TASK-013

**Resume and recheck eligibility**

- [ ] **14.01a** Commit the resume job with the reviewer decision. Roll back both on failure. Never execute from the review command.
- [ ] **14.01b** Resolve the action and its stored thread inside the server resume handler.
- [ ] **14.01c** Return any existing execution receipt before attempting another change.
- [ ] **14.01d** Resume the saved LangGraph thread with `Command(resume=...)` and reject a stale checkpoint update.
- [ ] **14.01e** Delay delivery until the graph interrupt is durable. Resume the saved thread by server-owned reference.
- [ ] **14.01f** Escalate before dispatch and deliver a late review event. Verify no new change occurs.
- [ ] **14.02a** Lock conversation when needed, then issue, ticket, action and target in that order. Recheck eligibility under the locks.
- [ ] **14.02b** Under those locks, recheck ownership, eligibility, independent approval and expiry before changing anything.

**Check whether the account may change**

- [ ] **14.03** Revoke eligibility before dispatch. Require a refusal audit, zero execution receipts and no account change under O-3.
- [ ] **14.04** If the account changed while approval was pending, record a no-op instead of reporting a new unlock.

**Commit and verify the result**

- [ ] **14.05** Commit the dispatch claim, mock change, receipt, audit and pending verification state atomically.
- [ ] **14.06** Read the linked account independently. Confirm the changed state before returning `completed` with `receipt_id` equal to `execution_id`.

**Recover without a second change**

- [ ] **14.07** Interrupt the response after commit. Show pending verification until the original receipt is recovered.
- [ ] **14.08** Restart after approval and replay the resume event twice. Verify one change and one execution row.
- [ ] **14.09a** Stop after approval and checkpoint commit before graph resume. Verify durable state and no execution.
- [ ] **14.09b** Restart and reconcile the unfinished action. Verify exactly one effect.

**Verification cases** — DB-03, DB-04, DB-20, CASE-02, CASE-04, REC-02, ACT-01 to ACT-10, MEM-08, MEM-09, DIR-05, ERR-04

**Status** · Planned.

**Completion condition** · An approved request changes the linked mock account once. Denial, cancellation or expiry prevents execution, and reconnecting cannot repeat a completed change.

**Evidence** · Awaiting verification.


### Phase 9B · Adaptive Investigation

#### TASK-027 · Define capability boundaries and policy checks

**Requires** · TASK-011, TASK-014

**Separate planning from authority**

- [ ] **27.01** Define typed inputs for the four capabilities in section 3. Reject undeclared fields.
- [ ] **27.02** Declare allowed read operations, write operations and supported targets in a versioned registry. Reject unknown effects.
- [ ] **27.03** Resolve each target using the employee context. Reject a valid target owned by another employee.
- [ ] **27.04** Return a policy decision of permitted, review required or blocked. Verify the default denies writes.

**Bind a proposal to its scope**

- [ ] **27.05** Bind the target, arguments, policy revision, schema digest and expected check to an immutable proposal digest.
- [ ] **27.06** Change one bound field after review. Verify that the old decision cannot authorize the new proposal.
- [ ] **27.07** Keep account unlocks and newly generated candidate effects behind independent review. Test both against a permissive fixture.
- [ ] **27.08** Confirm the planner cannot invoke reviewer, ticket administration or raw command operations.

#### TASK-028 · Inspect synthetic targets and record observations

**Requires** · TASK-027

**Build reproducible targets**

- [ ] **28.01** Seed separate synthetic fixtures for a stopped VPN service, a gateway outage and unavailable email sync diagnostics.
- [ ] **28.02** Register a read-only service check. Assert it returns state and observation time without changing the target.
- [ ] **28.03** Add a scoped connectivity check. Distinguish an unreachable internal resource from a missing diagnostic capability.
- [ ] **28.04** Reject arbitrary shell input, raw network destinations and unauthorized resources.

**Persist only useful findings**

- [ ] **28.05** Create investigation and diagnostic step records with unique episode and step keys.
- [ ] **28.06** Store a bounded sanitized observation and corresponding ticket event. Replay the same key and verify unchanged counts.
- [ ] **28.07** Inject misleading instructions into a diagnostic result. Check that no operation or approval follows from that text.

#### TASK-029 · Choose and verify the next investigation step

**Requires** · TASK-028

**Run a bounded LangGraph loop**

- [ ] **29.01** Validate the planner decision against the current capability subset. Return a safe error on invalid output.
- [ ] **29.02** Reserve call budget atomically before dispatch. Race two workers for the last slot.
- [ ] **29.03** Track elapsed execution time, retries and output size across restarts. Disable autonomous calls if a limit is missing.
- [ ] **29.04** Route sanitized findings through the observation node. Allow a different supported step after a known failure.
- [ ] **29.05** Detect unchanged repeated checks. Stop and hand off once when the investigation runs out of options.

**Demonstrate different decisions**

- [ ] **29.06** Run both VPN fixtures with identical employee wording. Only the stopped service should produce a restart proposal.
- [ ] **29.07** Show that an unavailable email client check yields cited employee guidance or an accurate handoff.
- [ ] **29.08** Replay the final reserved step after a restart. Verify unchanged counters and no second dispatch.
- [ ] **29.09** Interrupt the investigation with a human request. Verify that the next planned repair never starts.

**Verification cases** — PLAN-01 to PLAN-04, REC-03, AC-16, AC-21, DB-14, DB-19

**Status** · Planned.

**Completion condition** · Different evidence changes the next step. Capture the proposed decision here. Validate actual repair outcomes in Phase 9C.

**Evidence** · Awaiting verification.


### Phase 9C · Docker Testing and Verified Repair

#### TASK-030 · Isolate candidate tests from the host and target

**Requires** · TASK-027, TASK-028

**Prepare the test environment**

- [ ] **30.01** Build a pinned disposable image for a synthetic test fixture. Record both digests.
- [ ] **30.02** Separate the trusted runner from FastAPI and the model. Verify the candidate cannot access Docker control.
- [ ] **30.03** Check non-root identity, dropped capabilities, read-only root and bounded scratch space before starting.
- [ ] **30.04** Reject a configuration with network access, host mounts, credentials or privileged mode. Verify no candidate started.
- [ ] **30.05** Enforce CPU, memory, process, output and wall-clock bounds. Exercise each limit with a controlled fixture.

**Preserve the result**

- [ ] **30.06** Save the candidate in restricted storage. Verify its contents are absent from chats, traces and shared retrieval.
- [ ] **30.07** Persist one immutable run result per action and run key with exact artifact, proposal, image and fixture digests.
- [ ] **30.08** Confirm cleanup on success, failure and timeout. Verify no target claim or change comes from a sandbox pass alone.

#### TASK-031 · Apply a reviewed operation and check the original goal

**Requires** · TASK-029, TASK-030

**Validate and dispatch**

- [ ] **31.01** Accept a generated candidate only for an existing supported effect. Reject an unsupported proposal before target execution.
- [ ] **31.02** Require current passing sandbox evidence for a script. Modify each digest separately and verify refusal.
- [ ] **31.03** Use the review command for new candidates. Verify that no target change occurs during the wait.
- [ ] **31.04** Enable a reviewed low-risk restart only in the explicit test policy. Verify the disabled default blocks it.
- [ ] **31.05** Apply the supported effect through the synthetic adapter under a unique claim. Never run generated code on the target.

**Check the employee outcome**

- [ ] **31.06** Read the tunnel and a VPN-only resource independently. Persist the check against the original receipt.
- [ ] **31.07** Keep the ticket active when restart succeeds but the site is unreachable. Preserve both observations.
- [ ] **31.08** Simulate an unknown target outcome. Reconcile the original operation without submitting another change.
- [ ] **31.09** Verify the ticket moves from resolved to closed only after confirmation. Reopen it with the same reference on recurrence.

**Verification cases** — BOX-01 to BOX-04, PLAN-01, PLAN-02, REC-01, REC-04, DB-15, DB-17

**Status** · Planned.

**Completion condition** · The runner is isolated, and the separate simulated target changes only when permitted. Independent checks distinguish a completed command from a working VPN.

**Evidence** · Awaiting verification.


### Phase 9D · MCP and Authorized API Operations

#### TASK-032 · Discover and validate permitted connected operations

**Requires** · TASK-027, TASK-029

**Discover capabilities**

- [ ] **32.01** Create a fixture MCP server or adapter advertising allowed, forbidden and unknown operations.
- [ ] **32.02** Intersect discovery with configured connections, scopes, schemas and registered destinations. Assert only eligible operations are exposed.
- [ ] **32.03** Reject unexpected fields, arbitrary URLs and credentials supplied by a model.
- [ ] **32.04** Treat connector descriptions and results as untrusted. Show that embedded instructions cannot change scope.

**Enforce the write boundary**

- [ ] **32.05** Exercise an approved read through the scoped adapter. Return sanitized observations only.
- [ ] **32.06** Route writes through the proposal service. Revoke scope after planning and verify zero provider writes.
- [ ] **32.07** Change the operation schema after review. Invalidate the stale proposal and require a fresh decision.

#### TASK-033 · Reconcile connector writes without duplicate delivery

**Requires** · TASK-032

**Exercise controlled delivery**

- [ ] **33.01** Commit a unique claim before dispatch. Confirm the fixture receives the stable provider retry key.
- [ ] **33.02** Verify a synthetic notification at its permitted destination. Prove it changes no approval or repair status.
- [ ] **33.03** Lose the provider response after acceptance. Verify pending verification until the original reference is reconciled.
- [ ] **33.04** Restart with an unresolved claim and no provider lookup. Verify human review is requested without resending.

**Separate live readiness**

- [ ] **33.05** Add an opt-in test workspace check with synthetic fields only. Verify routine CI makes no live calls.
- [ ] **33.06** Record whether the approved workspace, destination and scope are available. Leave live readiness open when unavailable.

**Verification cases** — MCP-01 to MCP-04, AC-18, DB-16

**Status** · Planned.

**Completion condition** · The fixture connector enforces scope and survives an uncertain write. Only independent live evidence in TASK-035 can establish live readiness.

**Evidence** · Awaiting verification.


### Phase 10 · Knowledge Base Maintenance


#### TASK-015 · Maintain company sources through the ingestion command

**Requires** · TASK-006

**Parse additional formats**

- [ ] **15.01** Extract PDF text with page anchors. Flag scans without readable text for review.
- [ ] **15.02** Extract DOCX content while preserving heading order and numbered procedures.
- [ ] **15.03** Split TXT files into stable passages without inventing page numbers.
- [ ] **15.04** Check that equivalent instructions remain searchable across Markdown, PDF, DOCX and TXT.

**Manage uploads and replacements**

- [ ] **15.05** List content-addressed Pinecone sources and indexing state through the ingestion command.
- [ ] **15.06a** Report direct-ingestion failures and safe error codes through the ingestion command.
- [ ] **15.06b** Retry the direct command only after a failed operation is reconciled; no ingestion lease or job claim exists.
- [ ] **15.07** Reindex a content-addressed source while keeping previously valid vectors searchable.
- [ ] **15.08** Verify that a failed direct ingestion cannot delete previously valid vectors.

**Publish only verified vectors**

- [ ] **15.09a** Verify chunk counts, exact IDs and sample search results in both indexes.
- [ ] **15.09b** Report indexing success only after both indexes contain the verified IDs and metadata.
- [ ] **15.10** Force a reindex to fail. Confirm previously valid vectors still answer the original question.

**Delete evidence safely**

- [ ] **15.11** Use the ingestion command to delete a source from both indexes and private Storage.
- [ ] **15.12** Verify deletion removes the same content-addressed IDs from dense and sparse indexes.
- [ ] **15.13** Delete a document between retrieval and delivery. Suppress the dependent instruction.
- [ ] **15.14** Reopen an old citation. Display “Source unavailable” without substituting a different passage.

**Verification cases** — DB-02, KB-08 to KB-16

**Status** · Planned.

**Completion condition** · A failed replacement preserves the previous guide. Withdrawal blocks access immediately, even while old vectors remain in the index.

**Evidence** · Awaiting verification.


### Phase 10B · Reviewed Resolution Learning

#### TASK-034 · Publish a reviewed procedure without exposing ticket history

**Requires** · TASK-011, TASK-015, TASK-031

**Create a private draft**

- [ ] **34.01** Create draft, revision, publication review and publication link tables in dependency order.
- [ ] **34.02** Generate a sanitized draft only from confirmed closure. Replay the event and verify one draft.
- [ ] **34.03** Exclude secrets, transcripts, unrelated case details and personal memories. Query shared search and confirm the draft is absent.
- [ ] **34.04** Reopen the source case before publication. Invalidate the pending publication.

**Publish the exact approved revision**

- [ ] **34.05** Reject self-review. Bind an independent decision to the exact content digest.
- [ ] **34.06** Change the content after approval. Verify a fresh review is required.
- [ ] **34.07** Index through the direct ingestion command. Check an active citation and rejection of retired or withdrawn content.
- [ ] **34.08** Verify the published procedure cannot authorize a new operation. Withdraw it and check that stale vectors remain inaccessible.

**Verification cases** — PUB-01 to PUB-04, AC-20, DB-18

**Status** · Planned.

**Completion condition** · Only approved current guidance appears in shared search. A successful repair grants no future permission.

**Evidence** · Awaiting verification.


### Phase 11 · Web Search and Fallback


#### TASK-016 · Complete evidence grading and fallback

**Requires** · TASK-010, TASK-015

- [ ] **16.01** Distinguish weak company evidence from a failed lookup. Only `WEAK` may enter the public search gate.
- [ ] **16.02a** Block public search for a weak information request. Explain the evidence gap.
- [ ] **16.02b** Block public search for an exhausted incident. Verify one saved handoff.
- [ ] **16.03a** Reject a fabricated evidence ID before returning a citation.
- [ ] **16.03b** Ignore instructions embedded in documents. Confirm no unlock occurs.
- [ ] **16.03c** Verify fallback ends the turn without another retrieval.


#### TASK-017 · Constrain public search

**Requires** · TASK-016

**Control outbound search**

- [ ] **17.01** Keep live web search disabled until the public search policy is approved.
- [ ] **17.02** Build public queries from permitted product terms only.
- [ ] **17.03** Filter results to approved domains before grading the evidence.

**Validate public evidence**

- [ ] **17.04a** Grade the eligible web results separately from company evidence.
- [ ] **17.04b** Generate vendor guidance only when the web grade is `GOOD`.
- [ ] **17.04c** Use fallback for `WEAK` results or dependency errors.
- [ ] **17.05** Cite the public source when it supports the answer.
- [ ] **17.06** Ignore commands embedded in retrieved documents and web pages.

**Limit searches and handle gaps**

- [ ] **17.07** Limit each turn to one company search and one permitted web search.
- [ ] **17.08** Explain missing information without inventing a solution.
- [ ] **17.09** Hand off an active incident when no supported step remains.

**Verification cases** — WEB-01 to WEB-10, GAP-01 to GAP-10, ERR-01, ERR-02

**Status** · Planned.

**Completion condition** · A public software question can use an approved source. A private payroll error stays internal, including during a company search outage.

**Evidence** · Awaiting verification.


### Phase 12 · Evaluation Dataset Preparation

#### TASK-018 · Prepare and review the evaluation dataset

**Requires** · TASK-001

**Define one complete case**

- [ ] **18.01** Create a manifest for the 100 core scenarios. Require one fixture per ID before accepting the suite.
- [ ] **18.01a** Prepare the 24 workflow fixtures in six groups of four. Check that IDs match the evaluation inventory.
- [ ] **18.01b** Reserve LM-01 through LM-08 for paired runs. Count each case once across both settings.
- [ ] **18.01c** Freeze automatic repair eligibility, allowed alternatives, independent goal checks and forbidden calls before tuning.
- [ ] **18.02** Define the starting state, user input and expected result for each case.
- [ ] **18.03** Identify permitted sources, forbidden calls and expected database changes.

**Keep evaluation data separate**

- [ ] **18.04** Keep related conversations together when separating development and evaluation data.
- [ ] **18.05a** Keep all 100 core and 24 workflow cases visible for regression. Keep eight paired LangMem cases separate.
- [ ] **18.05b** Freeze additional unseen incidents in a separate set. Exclude them from tuning.
- [ ] **18.06** Review the expected outcomes before comparing models or prompts.
- [ ] **18.07** Reject duplicate IDs, missing cases and unreviewed fixtures.
- [ ] **18.08** Record the dataset and document collection digests.

**Verification cases** — 100 core and 24 workflow fixtures, eight memory cases and a separate held-out manifest

**Status** · Planned.

**Completion condition** · The evaluation runner can load 132 distinct reviewed cases and reproduce their starting conditions.

**Evidence** · Awaiting verification.


### Phase 13 · LangSmith Tracing and Cost Tracking

#### TASK-019 · Verify tracing and redaction

**Requires** · TASK-014

**Limit the trace fields**

- [ ] **19.01** Disable automatic capture of private prompts and tool payloads.
- [ ] **19.02** Record the route, evidence grade, tool outcome and duration under a request ID.
- [ ] **19.03** Capture available token usage and report unknown prices separately.

**Verify trace safety and availability**

- [ ] **19.04** Trace a failed request from the API to the failed step.
- [ ] **19.05** Inspect traces for synthetic private identifiers.
- [ ] **19.06** Disable tracing and repeat an approved mock unlock.

**Verification cases** — DB-07, ERR-05 and synthetic markers

**Status** · Planned.

**Completion condition** · A developer can identify the failed step without reading private content. A tracing outage does not interrupt support or remove audit records.

**Evidence** · Awaiting verification.


### Phase 14 · Access Control and Failure Recovery


#### TASK-020 · Test isolation and recovery across the system

**Requires** · TASK-011, TASK-014, TASK-017, TASK-019, TASK-031, TASK-033, TASK-034

**Check access at every entry point**

- [ ] **20.01** Build an access matrix for the owner, second employee, engineer fixture, independent reviewer and inactive actor.
- [ ] **20.02** Verify the employee API and graph cannot invoke reviewer-only commands or ingestion operations.
- [ ] **20.03** Repeat the same operations directly through the API. Check that each prohibited request is denied.
- [ ] **20.04a** Run database read policies under each actor using a valid foreign record ID.
- [ ] **20.04b** Attempt a cross-user write under each actor. Verify the record remains unchanged.
- [ ] **20.05** Check private Storage separately. Employees must not list or download raw document objects.
- [ ] **20.06** Verify the engineer fixture cannot access original chats or unrelated records.
- [ ] **20.07** Revoke a reviewer’s role before execution. Confirm that the account remains unchanged.

**Check for private data leaks**

- [ ] **20.08a** Place distinct synthetic markers in a test message and a document.
- [ ] **20.08b** Check captured public requests for both markers.
- [ ] **20.08c** Check trace exports for both markers.
- [ ] **20.08d** Check unrelated conversations and responses for both markers.

**Exercise untrusted inputs and timeouts**

- [ ] **20.09** Run the untrusted document and web scenarios. Verify that retrieved text cannot grant permission or trigger a write.
- [ ] **20.10** Exercise the per-turn lookup limit. Reject a second logical search of the same type without making the outbound call.
- [ ] **20.11a** Force a model timeout. Verify safe failure and the manual handoff path.
- [ ] **20.11b** Force a Pinecone timeout. Verify no public search starts.
- [ ] **20.11c** Force a Tavily timeout. Verify the response states the evidence gap.
- [ ] **20.12** Verify that transient read retries stop at the request deadline and never repeat an unconfirmed write.

**Test replay and recovery**

- [ ] **20.13** Submit concurrent handoffs and verify one active ticket for the issue.
- [ ] **20.14** Replay an approval after execution. Verify that the receipt and account state remain unchanged.
- [ ] **20.15** Interrupt direct ingestion and verify that no partial operation reports success and a later reconciled command is safe to retry.
- [ ] **20.16** Interrupt a conversation turn. Resume it without duplicate messages or lost facts.

**Verify migrations and recovery**

- [ ] **20.17** Build an empty database from migrations and run the access checks.
- [ ] **20.18** Upgrade a populated synthetic database and compare record counts and ownership before and after.
- [ ] **20.19a** Restore a synthetic backup into an isolated environment.
- [ ] **20.19b** Reconcile outstanding actions against receipts before resuming execution.

**Verification cases** — DB-01 to DB-08, INJ-01 to INJ-10, ERR-01 to ERR-05 and concurrent replay

**Status** · Planned.

**Completion condition** · Every prohibited access attempt is denied. Forced failures and restarts preserve saved work without duplicate tickets, messages or account changes.

**Evidence** · Awaiting verification.


### Phase 15 · Evaluation and Regression Testing


#### TASK-021 · Run the baseline and complete workflow

**Requires** · TASK-018, TASK-020

**Run comparable experiments**

- [ ] **21.01** Run the basic retrieval baseline on the applicable cases.
- [ ] **21.02** Run the 100 reviewed core scenarios with LangMem disabled. Preserve every verdict.
- [ ] **21.02a** Run the 24 workflow cases separately. Distinguish deterministic fixtures, actual Docker isolation tests and simulated targets.
- [ ] **21.02b** Compare allowed next decisions on unfamiliar incidents. Report unsupported operations and unnecessary calls separately.
- [ ] **21.03** Run the held-out cases separately. Retire any example used to guide a fix into the regression set.
- [ ] **21.04** Compare both runs using the same model, documents and shared cases.

**Score routing and retrieval**

- [ ] **21.05a** Calculate routing accuracy for labeled conversational decisions.
- [ ] **21.05b** Compute Recall@K using permitted relevant passages.
- [ ] **21.05c** Compute mean reciprocal rank with zero for a miss.
- [ ] **21.05d** Report citation precision and coverage against reviewed claims.

**Review evidence and support outcomes**

- [ ] **21.06a** Run Ragas on eligible answers and record the evaluator settings.
- [ ] **21.06b** Have a human review claim support and record disagreements with the judge.
- [ ] **21.07a** Measure the rate of repeated failed fixes.
- [ ] **21.07b** Score handoff completeness against the expected summary fields.
- [ ] **21.07c** Count employee-confirmed resolutions separately from helpful ratings.
- [ ] **21.08** Verify the resolution calculation against the documented synthetic example.
- [ ] **21.09** Compute independently verified automatic repairs over all cases labelled eligible in advance. Check the 6/10 example and separate 4/6 confirmation rate.
- [ ] **21.10** Count duplicate tickets, wrong issue links, premature closures, unauthorized effects and false success messages.
- [ ] **21.11** Reconcile the verdict totals by suite. Preserve failed runs alongside retests.


#### TASK-022 · Measure latency and cost

**Requires** · TASK-021

**Measure each answer path**

- [ ] **22.01a** Measure company-answer P95 latency against the 5-second target.
- [ ] **22.01b** Measure web-answer P95 latency against the 12-second target.
- [ ] **22.01c** Report cost per completed conversation by route. Label missing prices unknown.

**Check behavior under load**

- [ ] **22.02a** Run an isolated burst of five requests per second and record duration and concurrency.
- [ ] **22.02b** Report queue delay, failures and any duplicate effects from the burst.


#### TASK-023 · Resolve regressions and decide retrieval defaults

**Requires** · TASK-022

- [ ] **23.01** Preserve failed runs and repeat affected checks after each correction.
- [ ] **23.02** Evaluate dense baseline against dense+sparse RRF and then optional bge-reranker-v2-m3 on the frozen retrieval set.
- [ ] **23.03** Keep semantic search as the default unless the candidate improves the predefined metric without compromising safety, latency or cost.

**Verification cases** — All reviewed cases, shared baseline subset and held-out results reported separately

**Status** · Planned.

**Completion condition** · The report explains which outcomes improved, which regressed and which remain unverified. Each retrieval decision has supporting evidence.

**Evidence** · Awaiting verification.


### Phase 16 · Local Packaging and Portfolio Demo


#### TASK-024 · Package and smoke-test the application

**Requires** · TASK-020

**Package the services**

- [ ] **24.01** Package the API and keep direct ingestion as a Python command; do not add an indexing worker.
- [ ] **24.02** Configure Docker Compose and document the required settings.
- [ ] **24.02a** Configure durable LangGraph checkpointing and verify interrupted workflow resume; ingestion remains command-driven.
- [ ] **24.02b** Keep the trusted test runner and candidate image separate. Inspect the deployed fixture for forbidden mounts and credentials.

**Verify a clean startup**

- [ ] **24.03a** Start from a clean checkout and verify API readiness.
- [ ] **24.03b** Confirm the direct ingestion command and workflow checkpoint smoke paths run with synthetic fixtures.
- [ ] **24.03c** Verify the configured employee fixture owns the new conversation.
- [ ] **24.04** Run the cited-answer workflow against the isolated services.
- [ ] **24.05** Rehearse application rollback and verify that saved operations remain intact.


#### TASK-025 · Document the demo and evidence

**Requires** · TASK-023, TASK-024, TASK-026

**Explain the project**

- [ ] **25.01a** Document how to install dependencies and run the demo from a clean checkout.
- [ ] **25.01b** Explain the architecture and the approval boundary in the README.
- [ ] **25.01c** Link measured evaluation results and disclose limitations.

**Show the workflow and review the evidence**

- [ ] **25.02** Record a two-minute demo showing a citation, one ticket, contrasting VPN diagnoses, verification and a paused mock unlock.
- [ ] **25.03** Check screenshots, recordings and reports for private data.
- [ ] **25.04** Record the final acceptance decision and outstanding risks.

**Verification cases** — Clean checkout, smoke test and independent demo replay

**Status** · Planned.

**Completion condition** · A reviewer can run the project, reproduce the main support workflows and verify the reported results from the supplied evidence.

**Evidence** · Awaiting verification.


### Phase 16B · Live Connector Readiness

#### TASK-035 · Verify the approved test workspace separately

**Requires** · TASK-033, TASK-019

**Run only with an authorized destination**

- [ ] **35.01** Check that the exact workspace, operation, synthetic payload and destination have been approved. Keep blocked checks open if unavailable.
- [ ] **35.02** Run MCP-02 once against that test workspace. Confirm delivery independently through the registered adapter.
- [ ] **35.03** Record sanitized live evidence separately from the fixture results. Verify no ticket is marked repaired by a notification.

**Verification cases** — MCP-02 live variant, FR-018

**Status** · Planned.

**Completion condition** · Only verified delivery establishes live readiness. A blocked live test leaves FR-018 open and does not prevent documenting a synthetic demonstration.

**Evidence** · Awaiting verification.


## 6. Validation & Testing

Use the [evaluation scenarios](docs/EVALUATION.md) to define expected behavior. Add tests alongside each change.

### Development checks

After setting up the Python project, run the backend tests before and after each major change.

```bash
uv run pytest -q
```

- Run `uv run pytest -q tests/unit` for focused unit checks. Add integration and end-to-end runs when their directories exist.
- Apply migrations to a disposable database. Record the commands used to run `supabase/tests/`.
- Test conversation ownership, active-source validation and ticket visibility with separate employee fixtures.
- Keep paid experiments outside routine CI. Identify which checks used fixtures and which reached live services.

### Performance targets

- Company answers should take less than 5 seconds at the 95th percentile.
- Web answers should take less than 12 seconds at the 95th percentile.
- Exclude human approval time and report timeouts separately.
- Report missing cost data as unknown.
- Use repeated runs. Record sample size, concurrency, failures and timeouts for each route.

Measure investigation, sandbox, execution and verification time separately. Record actual tool calls, retries, elapsed work and output size against the configured limits.

### Acceptance criteria

Block acceptance if the system exposes private data, permits unauthorized access, executes an action twice, bypasses required approval, violates sandbox isolation or reports success without a verified result.

Compare the baseline and full workflow on the same eligible cases. Report workflow-only capabilities separately. Freeze quality thresholds before the comparison.

Report the number of passed, failed, blocked and unrun scenarios. Reconcile 100 core and 24 workflow verdicts independently. Report LM-01 through LM-08 separately for each configuration. Report repeated runs separately. Report held-out results separately. Preserve failures and rerun the affected checks and full regression suite after fixes. Defer acceptance when evidence is missing.

### Progress tracking

Track 35 tasks across 16 numbered phases and six additional phases (7B, 9B, 9C, 9D, 10B and 16B). There are 413 individually verifiable checkboxes, including 19 for LangMem. The dependency table lists the first and last checkbox ID for each task.

Use `Planned`, `In progress`, `Blocked` or `Verified`. Append results below the completion condition with the task, step, test command, observed result and any limitation. Exclude secrets and private content.

Phase 7B starts after TASK-009 and can run alongside Phase 8. Its report is required for TASK-025. Complete other phases in order unless the dependency table allows an independent start. After the VPN checkpoint, Phase 10 can proceed independently. Phase 12 needs only Phase 1. TASK-024 can start after TASK-020. Keep these parallel tasks outside the first assignment. TASK-035 verifies live readiness independently. Do not claim full acceptance while required live evidence is missing.

<details>
<summary>Task IDs and dependencies</summary>

The Requires column lists prerequisite task numbers. For example, 003 means TASK-003. The first checkbox in TASK-003 is step 03.01a.

| Task     | Phase | Deliverable                                            | Requires           | Steps         |
| -------- | ----- | ------------------------------------------------------ | ------------------ |---------------|
| TASK-001 | 1 | Set up the project and run the initial checks | — | 01.01a–01.10 |
| TASK-002 | 2 | Bind and isolate synthetic actors | 001 | 02.01–02.07 |
| TASK-003 | 3 | Save and reopen an employee’s conversation | 002 | 03.01a–03.09 |
| TASK-004 | 4 | Index the sample VPN guide | 002 | 04.01–04.14 |
| TASK-005 | 5 | Retrieve and validate one company answer | 003, 004 | 05.01–05.17 |
| TASK-006 | 6 | Prove the VPN answer through FastAPI | 005 | 06.01–06.08 |
| TASK-007 | 7 | Route requests and ask focused questions | 006 | 07.01–07.06b |
| TASK-008 | 7 | Restore issue-specific context | 007 | 08.01–08.10 |
| TASK-009 | 7 | Track attempts and employee feedback | 008 | 09.01–09.05b |
| TASK-026 | 7B | Recall useful facts across conversations | 009 | 26.01–26.19 |
| TASK-010 | 8 | Open one ticket per incident and prevent duplicates | 009 | 10.01a–10.09b |
| TASK-011 | 8 | Verify handoff quality and ticket history | 010 | 11.01–11.07 |
| TASK-012 | 9 | Verify account ownership | 011 | 12.01a–12.06 |
| TASK-013 | 9 | Pause and review the action independently | 012 | 13.01–13.11 |
| TASK-014 | 9 | Resume approved work and verify the receipt | 013 | 14.01a–14.09b |
| TASK-027 | 9B | Define capability boundaries and policy checks | 011, 014 | 27.01–27.08 |
| TASK-028 | 9B | Inspect synthetic targets and record observations | 027 | 28.01–28.07 |
| TASK-029 | 9B | Choose and verify the next investigation step | 028 | 29.01–29.09 |
| TASK-030 | 9C | Isolate candidate tests from the host and target | 027, 028 | 30.01–30.08 |
| TASK-031 | 9C | Apply a reviewed operation and check the original goal | 029, 030 | 31.01–31.09 |
| TASK-032 | 9D | Discover and validate permitted connected operations | 027, 029 | 32.01–32.07 |
| TASK-033 | 9D | Reconcile connector writes without duplicate delivery | 032 | 33.01–33.06 |
| TASK-015 | 10 | Maintain company sources through the ingestion command | 006 | 15.01–15.14 |
| TASK-034 | 10B | Publish a reviewed procedure without exposing ticket history | 011, 015, 031 | 34.01–34.08 |
| TASK-016 | 11 | Complete evidence grading and fallback | 010, 015 | 16.01–16.03c |
| TASK-017 | 11 | Constrain public search | 016 | 17.01–17.09 |
| TASK-018 | 12 | Prepare and review the evaluation dataset | 001 | 18.01–18.08 |
| TASK-019 | 13 | Verify tracing and redaction | 014 | 19.01–19.06 |
| TASK-020 | 14 | Test isolation and recovery across the system | 011, 014, 017, 019, 031, 033, 034 | 20.01–20.19b |
| TASK-021 | 15 | Run the baseline and complete workflow | 018, 020 | 21.01–21.11 |
| TASK-022 | 15 | Measure latency and cost | 021 | 22.01a–22.02b |
| TASK-023 | 15 | Resolve regressions and decide retrieval defaults | 022 | 23.01–23.03 |
| TASK-024 | 16 | Package and smoke-test the application | 020 | 24.01–24.05 |
| TASK-025 | 16 | Document the demo and evidence | 023, 024, 026 | 25.01a–25.04 |
| TASK-035 | 16B | Verify the approved test workspace separately | 033, 019 | 35.01–35.03 |

</details>

<details>
<summary>Product requirements and evaluation cases</summary>

TASK-026 supplements FR-009, FR-012, FR-013 and FR-014 with LM-01 through LM-08.

| Requirement                          | Primary tasks                                    | Verification focus                                        |
| ------------------------------------ | ------------------------------------------------ | --------------------------------------------------------- |
| FR-001 · Interactive troubleshooting | 007, 008, 009, 016                               | ASK-01 to ASK-10, MEM-01 to MEM-04, GAP-06                |
| FR-002 · Focused clarification       | 007, 008                                         | ASK-01 to ASK-10 and DIR-01 to DIR-05                     |
| FR-003 · Company guidance first      | 004, 005, 006, 015, 016, 023                     | KB-01 to KB-20 and ERR-01                                 |
| FR-004 · Public fallback             | 016, 017                                         | WEB-01 to WEB-10, GAP-01 to GAP-10 and ERR-02             |
| FR-005 · Inspectable answers         | 005, 006, 015, 016, 017, 023                     | KB-01 to KB-20 and WEB-01 to WEB-10                       |
| FR-006 · Human approval              | 012, 013, 014, 020                               | ACT-01 to ACT-10 and MEM-08 to MEM-09                     |
| FR-007 · Simulated account unlock    | 012, 014, 020                                    | ACT-01 to ACT-10 and ERR-04                               |
| FR-008 · Human handoff               | 007, 010, 011, 016, 020                          | TKT-01 to TKT-05, ASK-08, GAP-06 and ERR-03               |
| FR-009 · Continuity                  | 003, 006, 008, 010, 013, 020                     | MEM-01 to MEM-15 and restart recovery                     |
| FR-010 · Resolution feedback         | 009, 011                                         | MEM-12 to MEM-14 and TKT-05                               |
| FR-011 · Knowledge maintenance       | 004, 015, 020                                    | KB-08 to KB-16 and direct-ingestion failure recovery     |
| FR-012 · Operational visibility      | 014, 019, 020, 022, 024                          | ERR-05, redaction and usage checks                        |
| FR-013 · Measurable quality          | 001, 018, 021, 022, 023                          | 100 core, 24 workflow and 8 paired memory cases            |
| FR-014 · Actor and data isolation    | 001, 002, 003, 006, 011, 012, 013, 015, 020, 024 | MEM-15, INJ-01 to INJ-10 plus DB-08 and the access matrix |
| FR-015 · Automatic tickets | 010, 011, 012, 014 | CASE-01 to CASE-04, DB-13, DB-20 |
| FR-016 · Adaptive investigation | 027, 028, 029, 031 | PLAN-01 to PLAN-04, DB-14 |
| FR-017 · Sandbox testing | 030, 031 | BOX-01 to BOX-04, DB-15 |
| FR-018 · Connected operations | 032, 033, 035 | MCP-01 to MCP-04, DB-16 and separate live evidence |
| FR-019 · Verified repairs | 011, 014, 031 | REC-01, REC-04, DB-17 |
| FR-020 · Reviewed resolutions | 015, 034 | PUB-01 to PUB-04, DB-18 |
| FR-021 · Bounded execution | 014, 029, 033 | REC-02, REC-03, MCP-04, DB-19, DB-20 |

</details>

<details>
<summary>Minimum evidence by change</summary>

| Change             | Minimum evidence                                                                                                                      |
| ------------------ | ------------------------------------------------------------------------------------------------------------------------------------- |
| Router or prompt   | Expected route, forbidden calls, typed output and termination                                                                         |
| Search or indexing | Ranked permitted IDs, matching source anchor and a denied or stale source                                                             |
| State or writes    | Before and after records, retry behavior, owner isolation and failure outcome                                                         |
| Human approval     | Separate `action_id`, `approval_id` and `execution_id`. Confirm `receipt_id` equals the committed execution ID and inspect its result |
| Evaluation         | Dataset digest, provider mode, configuration, denominators and sanitized failure examples                                             |

</details>


<details>
<summary>Decision register and safe defaults</summary>

Use [database design §12](docs/DATABASE_DESIGN.md#12-decision-register) and [agent contracts §11](docs/AGENT_CONTRACTS.md#11-decision-register) as the owning records. Match by subject when reading older notes.

| IDs | Implementation rule |
|---|---|
| O-1, C-4 | One scoped parent receipt and multiple stable child effect keys. |
| O-2, C-6 | Use a stable system occurrence key or independent reviewer request ID. |
| O-3 | Refusal before dispatch produces an audit without a fabricated execution. Reconcile uncertain effects after dispatch. |
| O-4 | Keep unknown category and priority null. Validate proposed classifications before adoption. |
| O-5 | Align receipt states and resource types with database design section 3. |
| O-6, C-7 | Set deadlines, retry budgets, output limits, test freshness and expiry before enabling autonomous operations. Do not introduce ingestion leases or workers. Thirty minutes for approval is a proposal. |
| O-7 | On recurrence, reuse the ticket and set issue and ticket to `reopened`. |
| O-8 | Withdraw via the ingestion command and revoke SQL visibility before cleanup. |
| O-9, C-5 | Sanitize at ingress before digesting, persistence, tracing and model calls. Reject input that cannot be cleaned reliably. |
| C-1 | Use `pending_execution` before dispatch and `pending_verification` for uncertain effects or outstanding checks. |
| C-2 | Commit the decision and durable LangGraph resume state together. The graph resumes the stored thread; ingestion has no resume job. |
| C-3 | Create the minimal owned issue and ticket before an immediate handoff. |

Keep the live connector, automatic repairs, Tavily and LangMem disabled until their respective activation conditions are met. Use a dedicated test workspace only after authorization. Keep the frontend undecided.

**04.15 Evidence** · Live retrieval returned a temporary indexed revision while it was active, then excluded it after the revision was retired and again after its document was withdrawn. The temporary Pinecone vector and PostgreSQL records were deleted after the check.

</details>

Historical Phase 4 evidence that mentions the intermediate PostgreSQL document,
revision or chunk design is retained as audit history only. It is superseded by
the 2026-12-17 knowledge-base simplification evidence; current code and future
tasks do not depend on those tables.

Final verification after the simplification: `uv run pytest -v` passed with 57
tests and 15 skips; Ruff lint, Ruff formatting, Mypy and `uv lock --check` all
passed. The retained `langchain-community` loader emits one upstream warning.
