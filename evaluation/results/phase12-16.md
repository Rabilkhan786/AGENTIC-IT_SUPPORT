# Phase 12-16 evaluation report

## Dataset and references

The frozen manifests contain 100 core cases and 20 held-out workflow cases,
with 120 unique IDs. Dataset validation passed. Eight KB cases have
independently prepared reference answers and Pinecone chunk IDs. Their source
hashes match active local Markdown documents, and the selected IDs were found
in both dense and sparse indexes. VPN search results were not present on
index fetch, so those cases were excluded rather than labelled speculatively.

The remaining rows remain outside numeric RAG scoring. Sixteen core rows are
explicitly blocked for missing or contradictory evidence. Workflow,
ticketing, approval, MCP, security and recovery rows require their existing
isolated behavioral tests, not a fabricated answer-quality label.

## Runner and live results

`evaluation/run_evaluation.py` now supports Basic RAG, Agentic RAG, four
retrieval ablations, Ragas input generation, monotonic timing, LangChain usage
metadata and checkpoint resume. The validated-set guarded preflight was 200
provider calls, below the approved 600-call limit.

The checkpoint contains 16 Basic/Agentic records and 32 ablation records.
New checkpoints are accepted only when the dataset, mode, ablation and
retrieval configuration identity matches the current run:

- Basic RAG: 8/8 completed.
- Agentic RAG: 5 answered, 2 safe limited failures, 1 existing 30-second
  workflow timeout.
- Retrieval ablations: 8 rows each for dense, sparse, hybrid with reranking,
  and hybrid without reranking.

## Latency and usage

| System | Measured rows | Mean | P50 | P95 | Reported tokens |
| --- | ---: | ---: | ---: | ---: | ---: |
| Basic RAG | 8 | 12.91s | 10.64s | 29.18s | 9,759 |
| Agentic RAG | 7 | 14.61s | 9.80s | 24.29s | 31,605 |

## Retrieval ablations

| Mode | Recall@5 | MRR | Mean retrieval latency |
| --- | ---: | ---: | ---: |
| Dense | 0.500 | 0.500 | 7.14s |
| Sparse | 0.333 | 0.500 | 8.21s |
| Hybrid + rerank | 0.500 | 0.500 | 7.37s |
| Hybrid without rerank | 0.583 | 0.292 | 6.89s |

These eight rows repeat the same two source questions, so they are not an
independent quality benchmark.

## Ragas and external blockers

Ragas judging was attempted for 32 metric jobs after the replacement key was
loaded. Direct Groq authentication succeeded, but the judge run produced no
usable aggregate: requests hit the model TPM limit (HTTP 429), some calls
were incomplete, and the client rejected requests with `n > 1`. The runner
now records this as blocked and reports no fabricated Ragas score. LangSmith
remains blocked independently by its HTTP 403 workspace authorization
response.

The earlier approved GitHub MCP operation remains independently verified, but
the current environment still lacks the approved live GitHub configuration.
No new external mutation was performed during this evaluation.

## Regression

- `115 passed`, 1 existing deprecation warning.
- Ruff, mypy, lock validation and dataset/reference validation passed.
- `Backend/src/it_support/conversations.py` is currently formatted correctly.
- `git diff --check` still reports the existing dirty-worktree whitespace and
  CRLF findings.

The actual live records are in `evaluation/results/live-evaluation.json`.
