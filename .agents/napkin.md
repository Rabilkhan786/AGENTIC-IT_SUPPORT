# Napkin Runbook

## Curation Rules
- Re-prioritize on every read.
- Keep recurring, high-value notes only.
- Max 10 items per category.
- Each item includes a date and an explicit `Do instead:` action.

## Execution & Validation
1. **[2026-12-17] Phase 4 verification gate**
   Do instead: run the focused Phase 4 suite, Ruff, and the full regression suite before marking PLAN items complete; do not commit or push.

## Project Decisions
1. **[2026-12-17] Direct, framework-first ingestion**
   Do instead: use LangChain loaders and splitters, direct Python execution, content hashes and manual exclusions; do not introduce OCR, ingestion workers, leases or job tables.
2. **[2026-12-17] Separate dense and sparse retrieval**
   Do instead: use BAAI/bge-base-en-v1.5 at 768 dimensions plus pinecone-sparse-english-v0 in separate Pinecone indexes, with stable chunk IDs and RRF evaluated against dense retrieval.
3. **[2026-12-17] Maintained Pinecone integration**
   Do instead: use `langchain-pinecone` stores, sparse embeddings, `PineconeRerank` and `EnsembleRetriever`; retain direct SDK calls only for exact staged-revision fetch checks.
4. **[2026-12-17] Loader compatibility boundary**
   Do instead: keep `langchain-community` loader imports isolated in `loaders.py` until a maintained replacement preserves PDF page metadata and DOCX/TXT behavior without an unapproved parser stack.
5. **[2026-12-17] Shared database boundary**
   Do instead: use `src/it_support/database.py` for restricted Psycopg connections and keep HTTP exception translation in FastAPI dependencies.
6. **[2026-12-17] Pinecone-owned knowledge metadata**
   Do instead: use content-hash-based IDs and source metadata in both Pinecone indexes; do not recreate PostgreSQL document, revision or chunk tables.

## User Directives
1. **[2026-12-17] Complete Phase 1–4 refactoring without commits**
   Do instead: review and verify all existing Phase 1–4 source, preserve approved security and business boundaries, and never commit or push.
2. **[2026-12-17] Simplify knowledge-base lifecycle**
   Do instead: keep original files in private Storage, index content-addressed chunks directly, and do not claim cross-provider atomicity.
