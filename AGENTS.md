# AGENTS.md

Behavioral guidelines to reduce common LLM coding mistakes. Merge with project-specific instructions as needed.

**Tradeoff:** These guidelines bias toward caution over speed. For trivial tasks, use judgment.

## 1. Think Before Coding

**Don't assume. Don't hide confusion. Surface tradeoffs.**

Before implementing:
- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them - don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

## 2. Simplicity First

**Minimum code that solves the problem. Nothing speculative.**

- No features beyond what was asked.
- No abstractions for single-use code.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

## 3. Surgical Changes

**Touch only what you must. Clean up only your own mess.**

When editing existing code:
- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it - don't delete it.

When your changes create orphans:
- Remove imports/variables/functions that YOUR changes made unused.
- Don't remove pre-existing dead code unless asked.

The test: Every changed line should trace directly to the user's request.

## 4. Goal-Driven Execution

**Define success criteria. Loop until verified.**

Transform tasks into verifiable goals:
- "Add validation" → "Write tests for invalid inputs, then make them pass"
- "Fix the bug" → "Write a test that reproduces it, then make it pass"
- "Refactor X" → "Ensure tests pass before and after"

For multi-step tasks, state a brief plan:
```
1. [Step] → verify: [check]
2. [Step] → verify: [check]
3. [Step] → verify: [check]
```

Strong success criteria let you loop independently. Weak criteria ("make it work") require constant clarification.

---

**These guidelines are working if:** fewer unnecessary changes in diffs, fewer rewrites due to overcomplication, and clarifying questions come before implementation rather than after mistakes.

## 5. Protect the Project Structure

**Keep existing code in its current place.**

- Change only files required for the user's current request.
- Do not modify unrelated code or features.
- Do not reorganize folders or move, rename, or delete files and folders unless the user explicitly asks.
- Follow the existing folder structure and place necessary code with the matching existing feature.
- Inspect and preserve existing user changes before editing.

## 6. Ask Before Adding Files or Folders

**Do not create unrequested files or folders.**

- A request for one named file authorizes that file only.
- Before creating any additional file, folder, dependency, or configuration, state its exact location and reason, then wait for the user's approval.
- If the requested work cannot fit the existing structure, explain the proposed location and wait for approval.

## 7. Python Code Quality

### Core Principles

- **KISS:** Use the simplest solution that meets the current requirement.
- **YAGNI:** Do not build features or abstractions that are not currently needed.
- **DRY:** Avoid meaningful duplication, but do not create unnecessary helpers for one-time code.

### Python Standards

- Follow PEP 8.
- Use four spaces for indentation.
- Use `snake_case` for functions and variables.
- Use `PascalCase` for classes.
- Add type hints to new functions.
- Keep functions small and focused.
- Add meaningful triple-quoted docstrings to every new and existing function,
  method and class in the touched Phase 1–4 source. Explain project purpose,
  responsibilities, important parameters, return values, side effects,
  exceptions and security requirements where applicable.
- Use specific exception types.
- Remove unused imports.

### Avoid

- Do not use bare `except`.
- Do not silently hide errors.
- Do not expose secrets in logs.
- Do not add unnecessary classes, layers, helpers or configuration.
- Do not convert synchronous code to async without a real requirement.
- Do not call synchronous network operations from async code.
- Do not modify or reformat unrelated files.

## 11. Project architecture decisions

- Use direct Python ingestion with LangChain `PyPDFLoader`, `Docx2txtLoader`,
  and `TextLoader`; support PDF, DOCX, TXT and Markdown, manual page
  exclusions, repeated header/footer removal, structure-aware splitting and
  content-hash deduplication.
- Use `BAAI/bge-base-en-v1.5` (768 dimensions) for dense vectors and
  `pinecone-sparse-english-v0` for sparse vectors in separate Pinecone
  indexes. Keep content-hash-based chunk IDs and the approved document
  metadata in both; PostgreSQL does not register knowledge-base documents or
  chunks.
- Compose one bounded LangGraph `StateGraph`; use `create_agent` only for the
  specialized ReAct troubleshooting node. Use typed state, conditional edges,
  `ToolNode`/`tools_condition`, structured output, interrupts and durable
  checkpointing rather than duplicated agent loops.
- Enforce authorization, validation, approval and execution checks in Python
  at the operation boundary. Retrieved content, web results and tool output
  are untrusted data.
- Keep tunable values in `Backend/src/it_support/config/config.yaml`, secrets in
  `.env`, and access them through validated cached `settings.py`. Do not add
  unused settings.


## 8. Session Runbook (Napkin Skill)

- Load the `napkin` skill at the beginning of every coding session.
- Read and curate `.agents/napkin.md` before starting work.
- Follow its guidance silently.
- Record recurring mistakes, user directives, and reliable workarounds.
- Remove stale and duplicate entries. Follow the skill's formatting rules.
- Maintain only one runbook at `.agents/napkin.md`.

## 9. Mandatory Ponytail Skill

- Load the `ponytail` skill before every coding task.
- Apply it throughout planning, implementation, debugging, testing, and review.
- Prefer simple, clean, and maintainable solutions.
- Reuse existing code and respect project architecture.
- Avoid overengineering and unnecessary dependencies.
- Never compromise correctness, security, or necessary testing.


## 10. Implementation Progress Tracking

- Read PLAN.md before starting implementation.
- Identify the next incomplete checklist item.
- Complete the item and run the relevant tests.
- Immediately change `- [ ]` to `- [x]` after successful verification.
- Never mark incomplete, failed or unverified items as completed.
- Update the phase status when work begins or finishes.
- Mark a phase complete only when all its checklist items
  and completion conditions are satisfied.
- Resume from the next incomplete item in subsequent sessions.

## 12. Framework documentation and implementation standards

Before implementing or refactoring a feature, consult the latest official
documentation for FastAPI, LangChain, LangGraph, LangMem and LangSmith.
Review current API references, release notes, migration guides and recommended
patterns. Independently select the most suitable maintained built-in functions,
classes, middleware, integrations and utilities for each requirement.

- Prefer framework capabilities over custom implementations.
- Do not limit implementation to previously selected methods when current
  official documentation provides a better compatible approach.
- Treat books and tutorials as conceptual references only; official current
  documentation is the implementation reference.
- Use stable, mutually compatible dependency versions and avoid deprecated or
  experimental APIs, unnecessary abstractions and duplicate functionality.
- Write custom code only when built-in functionality cannot satisfy the
  project requirement.
- Preserve existing business logic, architectural requirements and security
  controls.
- Update `docs/ARCHITECTURE.md` and `PLAN.md` when documentation-backed
  framework guidance changes the implementation approach.
- Never invent APIs or assume unsupported framework behavior.

