# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes a date and an explicit `Do instead:` action.

## Execution & Validation
1. **[2026-12-18] Keep work scoped**
   Do instead: read `AGENTS.md`, `PLAN.md` and the relevant design section. Follow the current request. Resume the next open checklist item only when asked to continue the plan.
2. **[2026-12-18] Match checks to the change**
   Do instead: reuse focused checks for the affected behavior and failure paths. Group necessary tests by feature. Reserve broad evaluation for cross-cutting changes and final review. Never create a test file or evidence log per checklist item.
3. **[2026-12-18] Protect development data**
   Do instead: confirm the effective database and Storage targets before integration checks. An empty environment variable can fall back to `.env`. Skip live calls when offline work is requested. Never reset development data or delete existing records during cleanup.
4. **[2026-12-18] Track actual progress**
   Do instead: mark only completed, verified items in `PLAN.md`. Report blocked or skipped checks briefly. Keep historical results separate from the current run.

## Project Decisions
1. **[2026-12-18] Centralize configuration**
   Do instead: use `get_settings()` for environment values and secrets and `get_config()` for non-secret parameters in `config.yaml`. Import both from `it_support.config.settings`. Avoid duplicate defaults, unused parameters and a class per YAML section.
2. **[2026-12-18] Keep ingestion direct**
   Do instead: run `rag/ingestion.py` directly. Load and split each PDF, DOCX, Markdown or TXT source once. Keep LangChain loader imports in `loaders.py`. Preserve single-line text, headings, error codes and original PDF page numbers after manual exclusions. Skip OCR, a separate CLI, ingestion workers, leases and job tables.
3. **[2026-12-18] Keep storage responsibilities clear**
   Do instead: keep originals in private Supabase Storage and chunk text, vectors and source metadata in Pinecone. PostgreSQL holds business records and citations for saved replies. Never recreate document, revision or chunk registry tables.
4. **[2026-12-18] Protect existing indexes**
   Do instead: use shared `{document_id}#{ordinal}` IDs with the file digest and one-based chunk position. Verify content, processing settings and metadata in both indexes before reuse. Preserve valid data on failure and exclude partial or withdrawn sources. Storage and Pinecone writes are independent.
5. **[2026-12-18] Use hybrid retrieval**
   Do instead: use separate Pinecone indexes for `BAAI/bge-base-en-v1.5` (768 dimensions, cosine) and `pinecone-sparse-english-v0` (dot product). Use `langchain-pinecone` stores and `EnsembleRetriever` for weighted RRF with `chunk_id` deduplication. Evaluate `PineconeRerank` against hybrid results before enabling it. Use direct SDK calls only for ID checks and maintenance.
6. **[2026-12-18] Tavily is required**
   Do instead: search company guidance first. Call Tavily once inside `search_knowledge_base` when retrieval succeeds with weak evidence and a safe public query is possible. Exclude private details, check domains and cite the original source. Never bypass a company retrieval outage with web search.
7. **[2026-12-18] Preserve ownership and retries**
   Do instead: open restricted Psycopg connections through `Backend/src/it_support/database.py`. Translate HTTP errors in FastAPI dependencies. Validate turn input before database access. Bind the employee on the server, enforce ownership and RLS, and return the original turn’s current status on identical retries. A saved turn can still be queued.
8. **[2026-12-18] Keep one bounded workflow**
   Do instead: use one LangGraph `StateGraph` with the five routes and four capabilities in `AGENT_CONTRACTS.md`. Limit `create_agent` to ReAct troubleshooting. Use checkpoints for recovery, keep LangMem recall off pending evaluation and approval, and send only sanitized telemetry to LangSmith.
9. **[2026-12-18] Keep one ticket per issue**
   Do instead: open a ticket for a distinct incident, valid request or immediate handoff. Reuse it across retries, approvals, escalation and reopening. Skip greetings and general questions. Verify the original goal before resolution and obtain employee confirmation before closure.
10. **[2026-12-18] Separate approval, execution and verification**
   Do instead: enforce policy in Python. Require independent approval for mock unlocks and new repairs. Keep generated scripts inside isolated Docker tests. Apply permitted effects only through registered operations. Reconcile uncertain outcomes before retrying. Stop new repairs when the employee requests IT.

## User Directives
1. **[2026-12-18] Preserve simplified code**
   Do instead: change only the requested feature. Reuse working code and compatible framework methods. Check current official documentation for the relevant APIs. Avoid speculative layers, duplicate implementations and app-specific tools for each symptom.
2. **[2026-12-18] Keep code understandable**
   Do instead: add concise triple-quoted docstrings explaining why each function, method and class exists. Document important side effects or restrictions where relevant.
3. **[2026-12-18] Keep the frontend independent**
   Do instead: use local synthetic fixtures in the React and TypeScript demo. Leave backend integration to the joint session after frontend acceptance.
4. **[2026-12-18] Respect repository boundaries**
   Do instead: preserve existing user changes. Follow `AGENTS.md` for new files and dependencies. Do not commit or push without explicit permission.
