# Enterprise Agentic IT Support Copilot — Architecture

## 1. Architecture Overview

A backend-first Python application that combines Agentic RAG,
context-aware troubleshooting, external tool integration,
ticket management and human approval.

Use a single logical LangGraph workflow and one bounded
LangChain ReAct agent.

Reuse existing framework functionality and business services.
Do not introduce unnecessary architecture or infrastructure.

## 2. Technology Stack

| Technology | Responsibility |
| --- | --- |
| Python | Application and business logic |
| FastAPI | REST API |
| Pydantic | Data validation and structured contracts |
| LangChain | LLM integration, tools and ReAct agent |
| LangGraph | Conditional routing, state and checkpoints |
| Groq | LLM inference |
| BAAI/bge-base-en-v1.5 | Dense embeddings (768 dimensions) |
| Pinecone | Dense and sparse retrieval, fusion and reranking |
| Supabase PostgreSQL | Application data and persistent memory |
| Supabase Storage | Original knowledge documents |
| Psycopg | PostgreSQL access |
| Tavily | Public web search |
| MCP | External system integration |
| LangSmith | Tracing and observability |
| Ragas | RAG evaluation |
| Pytest | Behavioral and regression testing |
| uv | Dependency and environment management |

LangMem is deferred and is not a runtime requirement.

## 3. System Architecture

```mermaid
flowchart TD
    U[Employee] --> API[FastAPI]
    API --> C[Conversation Service]
    C --> G[LangGraph Router]

    G --> D[Direct Response]
    G --> Q[Clarification]
    G --> K[Agentic RAG]
    G --> A[ReAct Agent]
    G --> H[Human Handoff]

    K --> P[Pinecone Hybrid Retrieval]
    P --> R[Reranking and Evidence Grading]
    R -->|Sufficient| F[Grounded Answer]
    R -->|Insufficient| W[Governed Tavily Search]
    W --> V[Evidence Grading]
    V --> F

    A --> T[Approved Tools]
    T --> M[MCP Integration]
    M --> S[Authorization and Approval]
    S --> E[Execution and Verification]
    E --> A

    A --> F
    D --> O[Final Response]
    Q --> O
    F --> O
    H --> O

    C <--> DB[Supabase PostgreSQL]
    G <--> CP[PostgreSQL Checkpoints]
    P --> ST[Supabase Storage]
    O --> C
    O --> U
```

The components run within the existing backend application.
Separate microservices are not required.

## 4. Workflow Architecture

### 4.1 Routing

| Route | Responsibility |
| --- | --- |
| DIRECT | Greetings, general responses and saved ticket status |
| CLARIFY | Ask a focused question when information is missing |
| KNOWLEDGE | Retrieve, grade and generate a grounded answer |
| ACTION | Run bounded ReAct investigation or authorized operations |
| ESCALATE | Prepare a human IT handoff |

Ticket eligibility is independent of routing.

### 4.2 Request Flow

1. Validate the request and trusted employee identity.
2. Load the owned conversation and relevant issue context.
3. Claim the turn and check for duplicate requests.
4. Classify the message and select the appropriate route.
5. Create or reuse the issue and ticket when required.
6. Invoke the selected LangGraph workflow.
7. Validate the result and citations.
8. Persist the response, ticket updates and necessary audit records.

Do not repeat classification or retrieval unnecessarily.

Preserve the validated issue-thread binding before persistent
workflow execution.

## 5. Agentic RAG

### 5.1 Knowledge Ingestion

```mermaid
flowchart LR
    A[PDF / DOCX / MD / TXT] --> B[Document Loaders]
    B --> C[Text Processing]
    C --> D[Chunking]
    D --> E[Dense Embeddings]
    D --> F[Sparse Embeddings]
    E --> G[Dense Pinecone Index]
    F --> H[Sparse Pinecone Index]
    A --> I[Supabase Storage]
```

- Use existing LangChain loaders and text splitters.
- Preserve document hashes, source metadata and page or section references.
- Store original documents in private Supabase Storage.
- Store searchable chunks and vectors in Pinecone.
- Support manual ingestion, replacement and withdrawal.
- Exclude incomplete, staged and withdrawn documents.
- Reuse the existing publication.json eligibility marker.

Do not create PostgreSQL document or chunk catalog tables.

### 5.2 Retrieval

| Component | Approach |
| --- | --- |
| Dense embeddings | BAAI/bge-base-en-v1.5 |
| Dense dimensions | 768 |
| Dense similarity | Cosine |
| Sparse embeddings | pinecone-sparse-english-v0 |
| Sparse similarity | Dot product |
| Vector indexes | Separate dense and sparse Pinecone indexes |
| Hybrid fusion | Reciprocal Rank Fusion (RRF) |
| Reranking | PineconeRerank using bge-reranker-v2-m3 |
| Source identity | Shared stable chunk IDs |
| Citations | Verified source locations |

Keep retrieval parameters centralized in config.yaml.

### 5.3 Knowledge Workflow

```mermaid
flowchart TD
    A[Question and Relevant Context] --> B[Hybrid Retrieval]
    B --> C[Reranking]
    C --> D[Source Verification]
    D --> E[Evidence Grading]

    E -->|Good| F[Generate Grounded Answer]
    E -->|Weak| G{Useful Refinement Available?}

    G -->|Yes, within limit| B
    G -->|No| H{Eligible Public Question?}

    H -->|Yes| I[Tavily Search]
    H -->|No| L[Clarify or Escalate]

    I --> J[Verify and Grade Public Evidence]
    J -->|Good| F
    J -->|Weak| L

    F --> K[Validate Citations]
    K --> M[Final Response]
```

- Do not invoke ReAct for ordinary knowledge questions.
- Stop retrieval when sufficient evidence is available.
- Refine weak queries only within configured limits.
- Treat company retrieval failures differently from weak evidence.
- Do not use public search to bypass unavailable company knowledge.

### 5.4 Public Search

Use Tavily only when internal retrieval succeeds but leaves
an eligible public information gap.

- Allow at most one public search per turn.
- Sanitize outgoing queries.
- Restrict results to approved domains.
- Verify relevant evidence and original URLs.
- Distinguish public guidance from company policy.
- Never transmit private company or employee information.

## 6. ReAct Agent and Tools

Use LangChain create_agent() for adaptive investigations
and external operations.

```mermaid
flowchart TD
    A[Owned Issue Context] --> B[ReAct Agent]
    B --> C[Select Approved Tool]
    C --> D[Validate and Invoke Tool]
    D --> E[Observation]
    E --> B

    B --> F[Supported Response]
    B --> G[Request Approval]
    B --> H[Clarify or Escalate]
```

### Tool Capabilities

| Capability | Responsibility |
| --- | --- |
| Company knowledge search | Retrieve verified troubleshooting guidance |
| Public search | Governed retrieval of public technical information |
| Approved MCP tools | Read authorized external information or request supported operations |

Use maintained MCP adapters to discover and register approved tools.

- Expose only configured tool names and permitted resources.
- Obtain trusted employee and ticket context from the runtime.
- Apply built-in agent middleware for execution limits.
- Do not create custom tools for individual IT symptoms.
- Do not enforce an arbitrary number of tools.
- Demonstrate one real controlled MCP integration.

The agent cannot grant itself permissions or approval.

## 7. Action and Approval Architecture

```mermaid
flowchart TD
    A[Requested Operation] --> B[Policy Validation]
    B -->|Denied| X[Reject or Escalate]
    B -->|Allowed| C[Persist Action Proposal]

    C --> D{Approval Required?}
    D -->|Yes| E[Pause with LangGraph Interrupt]
    E --> F[Independent Reviewer]
    F -->|Denied| X
    F -->|Approved| G[Revalidate Proposal]
    D -->|No| G

    G --> H[Claim and Execute Once]
    H --> I[Persist Execution Receipt]
    I --> J[Independent Outcome Verification]

    J -->|Verified| K[Update Ticket and Report Outcome]
    J -->|Failed or Unknown| L[Reconcile or Escalate]
```

- Retain the controlled mock account unlock demonstration.
- Require independent approval for sensitive operations.
- Bind approval to the exact action proposal.
- Revalidate authority and target before execution.
- Prevent duplicate dispatch using durable claims and receipts.
- Reconcile uncertain remote outcomes before retrying.
- Report success only after independent verification.

Use LangGraph interrupt() and Command(resume=...) for
approval pause and resume.

## 8. Memory and Persistence

| Data | Storage |
| --- | --- |
| Employees and controlled accounts | Supabase PostgreSQL |
| Conversations and messages | Supabase PostgreSQL |
| Issues and confirmed facts | Supabase PostgreSQL |
| Troubleshooting attempts | Existing issue and investigation records |
| Tickets, events and handoffs | Supabase PostgreSQL |
| Proposals, approvals and execution records | Supabase PostgreSQL |
| Workflow checkpoints | LangGraph PostgreSQL checkpointer |
| Original documents | Supabase Storage |
| Searchable chunks and embeddings | Pinecone |

Preserve conversation continuity and issue-specific context.

Use server-owned issue and action thread IDs.
Keep runtime credentials, connections and raw retrieved passages
outside checkpoints.

Do not add a separate memory database.

## 9. Backend Structure

```text
Backend/
├── src/
│   └── it_support/
│       ├── main.py
│       ├── database.py
│       ├── conversations.py
│       ├── tickets.py
│       ├── diagnostics.py
│       ├── actions.py
│       ├── tools.py
│       ├── api/
│       │   ├── dependencies.py
│       │   ├── routes.py
│       │   └── schema.py
│       ├── config/
│       │   ├── settings.py
│       │   └── config.yaml
│       ├── rag/
│       │   ├── loaders.py
│       │   ├── text_processing.py
│       │   ├── embeddings.py
│       │   ├── vector_store.py
│       │   ├── ingestion.py
│       │   └── retrieval.py
│       ├── workflow/
│       │   ├── graph.py
│       │   ├── nodes.py
│       │   ├── state.py
│       │   ├── prompts.py
│       │   ├── memory.py
│       │   └── llm.py
│       └── observability/
│           └── logging.py
└── supabase/
    └── migrations/

tests/
docs/
pyproject.toml
uv.lock
.env
AGENTS.md
PLAN.md
README.md
```

This is the target structure after scope reconciliation.
Preserve existing package initialization files and migration history.

## 10. File Responsibilities

| File | Responsibility |
| --- | --- |
| main.py | FastAPI application initialization |
| api/dependencies.py | Trusted identity and database dependencies |
| api/routes.py | HTTP endpoints and service invocation |
| api/schema.py | API request and response models |
| database.py | Restricted database connections |
| conversations.py | Conversation persistence, issue context, turn claiming and workflow invocation |
| tickets.py | Ticket lifecycle, events, ownership and handoff |
| diagnostics.py | Authorized observations and necessary investigation limits |
| actions.py | Policy, proposals, approval, execution receipts and verification |
| tools.py | Model-facing tools and approved MCP registration |
| workflow/graph.py | Workflow routing and approval boundaries |
| workflow/nodes.py | Classification, retrieval, grading, generation and ReAct execution |
| workflow/state.py | Typed state and runtime contracts |
| workflow/prompts.py | LLM prompts |
| workflow/memory.py | PostgreSQL checkpointing |
| workflow/llm.py | Groq model initialization |
| rag/loaders.py | Document loading |
| rag/text_processing.py | Document cleaning and chunking |
| rag/embeddings.py | Embedding initialization |
| rag/vector_store.py | Pinecone index and vector-store access |
| rag/ingestion.py | Manual document ingestion and maintenance |
| rag/retrieval.py | Shared hybrid retrieval, reranking and source verification |
| config/settings.py | Environment settings and configuration loading |
| config/config.yaml | Non-secret application settings |
| observability/logging.py | Sanitized logging and tracing |

Each business rule must have one authoritative owner.

Tool definitions must delegate business logic to existing services.
Workflow nodes must not duplicate service implementation.

## 11. Security and Reliability

- Use server-bound synthetic identities for the demonstration.
- Enforce PostgreSQL ownership and RLS.
- Keep secrets in environment settings.
- Validate tool permissions and authorized targets.
- Treat external content as untrusted data.
- Use short database transactions.
- Never hold database transactions during provider calls or human waits.
- Preserve request idempotency and action recovery.
- Bound model calls, searches, tool calls and retries.
- Return transparent failures when providers are unavailable.
- Protect private data in logs and traces.

## 12. Performance

- Use the shortest valid workflow for each request.
- Avoid mandatory ReAct execution for knowledge answers.
- Reuse initialized embedding models and provider clients.
- Avoid repeated retrieval and evidence processing.
- Use asynchronous I/O where appropriate.
- Run independent reads concurrently when safe.
- Preserve current source eligibility checks before final delivery.

Measure actual latency, token usage and provider calls.
Do not weaken correctness or authorization to reduce response time.

## 13. Evaluation and Observability

Use:

- Pytest for behavioral and regression testing.
- Ragas for retrieval and grounded-answer evaluation.
- LangSmith for sanitized tracing and performance measurements.

Compare basic RAG with the final Agentic RAG workflow.

Detailed metrics and acceptance scenarios are defined
in EVALUATION.md.

## 14. Implementation Boundaries

- Use the existing backend and approved technology stack.
- Reuse maintained framework functionality.
- Keep custom code limited to necessary business logic.
- Maintain one retrieval pipeline and one bounded ReAct agent.
- Do not add unnecessary classes, wrappers or infrastructure.
- Remove confirmed obsolete runtime code after caller verification.
- Preserve existing data and applied migration history.
- Correct existing security defects even for retired features.
- Do not expand the scope defined in PRODUCT.md.

Implementation order and completion gates are defined in PLAN.md.