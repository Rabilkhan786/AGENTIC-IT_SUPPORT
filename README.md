# Enterprise Agentic IT Support Copilot

Backend-first AI Engineer portfolio project for a fictional company. The
copilot answers employee IT questions from approved knowledge, remembers
troubleshooting context, manages owned tickets, and handles sensitive actions
through independent approval.

## What it supports

- Hybrid dense/sparse retrieval with reranking and verified citations.
- Conditional Agentic RAG with bounded query refinement.
- Conversation memory, failed-attempt awareness and ticket reuse.
- Human escalation and synthetic account unlock with approval.
- Governed public search through the approved Tavily domains.
- One governed GitHub MCP integration with independent read-back verification
  when the approved GitHub configuration is available.
- PostgreSQL ownership/RLS and duplicate-request protection.

## Architecture

    Employee message -> FastAPI -> LangGraph router
      -> Knowledge retrieval -> grounded answer and citations
      -> Bounded action agent -> ticket/action services
         -> independent approval -> MCP receipt -> independent verification
      -> Supabase PostgreSQL and durable checkpoints

LangChain and LangGraph provide the model, tool and workflow capabilities.
Pinecone stores retrieval indexes, Supabase stores business records, Tavily is
limited to sanitized public queries, and the maintained LangChain MCP adapter
connects only to the approved GitHub server and repository.

## Setup

Requirements: Python 3.12 and uv.

1. Copy .env.example to .env and add development credentials.
2. Install the normal environment with uv sync.
3. Run the API with uv run uvicorn it_support.main:app --app-dir Backend/src.
4. Run the regression suite with uv run pytest -q.

Ragas is isolated in the evaluation dependency group because its native
dependency does not build in the active Python 3.14 environment:

    uv run --python 3.12 --group evaluation python evaluation/run_ragas_sample.py

LangSmith tracing is opt-in and limited to sanitized synthetic evaluation
callbacks. A valid LANGSMITH_API_KEY and the project
enterprise-it-support-copilot are required for remote traces.

## Demonstrations

1. Ask a VPN question and inspect the verified company citation.
2. Continue the same issue after a failed troubleshooting attempt; the ticket
   is reused.
3. Request the synthetic account unlock; an independent reviewer must approve.
4. Escalate an unresolved VPN issue; the approved GitHub MCP operation creates
   one issue and reads it back independently.
5. Submit an unsupported or unauthorized request; the copilot gives a safe
   limitation and performs no external mutation.

## Evaluation status

The repository contains 100 labelled core cases and 20 held-out workflow cases
under evaluation/datasets. Validate the split with:

    uv run python evaluation/validate_dataset.py

The live runner completed 8 Basic RAG rows, 5 answered Agentic rows, 2 safe
limited Agentic rows and 1 timed-out Agentic row, plus all
32 retrieval-ablation rows. The replacement Groq key passed direct
authentication, but Ragas judging produced no usable aggregate because of
Groq TPM rate limits, incomplete judge calls and an unsupported `n > 1`
request. No aggregate Ragas score is reported.

The latest offline regression result is 115 passing tests. The validated-set
guarded preflight was 200 calls, below the approved 600-call allowance.

The evaluation runner is available at `evaluation/run_evaluation.py` and saves
incremental results so interrupted runs resume without repeating completed
rows:

    uv run python evaluation/run_evaluation.py --live --max-provider-calls 600

The verified GitHub demonstration retained one synthetic issue in the private
it-support-demo repository. No source code was pushed there.

## Limitations

- This is a development and portfolio project, not a production deployment.
- The current database contains synthetic development identities only.
- LangSmith live tracing is blocked by HTTP 403 until the supplied personal
  key is authorized for the named project, or an authorized workspace/project
  configuration is supplied; no private traces were sent.
- Ragas judging remains blocked by provider rate limits and client request
  compatibility; direct Groq authentication is working.
- Only 8 cases have independently validated source/chunk references; 16 core
  cases are explicitly blocked for missing or contradictory evidence, and the
  remaining behavioral cases require dedicated fixtures.
- The previously verified GitHub MCP demonstration is historical; the current
  environment still needs the approved GitHub credential and target settings
  before another live mutation can run.
- Autonomous device repair, arbitrary scripts and Docker repair sandboxes are
  intentionally not supported.
