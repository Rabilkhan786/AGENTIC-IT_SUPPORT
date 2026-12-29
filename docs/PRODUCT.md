# Enterprise Agentic IT Support Copilot

## 1. Overview

An AI-powered Level 1 (L1) IT support copilot that helps employees
find company-approved solutions, troubleshoot technical problems,
perform authorized external operations and manage support tickets.

The project is a backend-first AI engineering portfolio project
for a single fictional organization.

## 2. Problem Statement

Employees frequently encounter IT problems such as VPN failures,
account lockouts, software issues and connectivity problems.

IT support teams spend significant time answering repetitive
questions, gathering information, investigating issues and
managing support tickets.

The copilot reduces repetitive support work through
knowledge retrieval, contextual troubleshooting and controlled
external integrations.

## 3. Users

| User | Responsibility |
| --- | --- |
| Employee | Ask questions, report issues and request IT assistance |
| IT Reviewer | Approve or reject sensitive external actions |
| IT Support Engineer | Handle escalated and unresolved issues |
| Administrator | Configure approved knowledge and external integrations |

The portfolio demonstration uses synthetic employee identities
and controlled external services.

## 4. Core Features

| Feature | Description |
| --- | --- |
| Agentic RAG | Retrieve company knowledge, evaluate evidence and generate grounded answers |
| Source Citations | Provide verifiable references to supporting documents and public sources |
| Public Search | Use Tavily when company knowledge is insufficient for an eligible public question |
| Contextual Troubleshooting | Investigate issues using confirmed facts, available tools and previous attempts |
| ReAct Agent | Select tools for complex investigations and external operations |
| MCP Integration | Connect to an approved external system through reusable MCP tools |
| Conversation Memory | Maintain conversation history and issue-specific context |
| Ticket Management | Automatically create, reuse, update, close and reopen support tickets |
| Human Approval | Require independent approval before sensitive operations |
| Action Verification | Verify actual outcomes before reporting successful execution |
| Human Escalation | Save unresolved issues with findings and troubleshooting history |
| Knowledge Management | Manually import, replace and withdraw approved company documents |

## 5. Supported Use Cases

| Use Case | Expected Outcome |
| --- | --- |
| Company IT question | Answer using verified company knowledge and citations |
| VPN connectivity problem | Investigate symptoms and provide relevant troubleshooting guidance |
| Software application failure | Identify missing information and suggest supported troubleshooting steps |
| Account unlock request | Perform a controlled synthetic account unlock after independent approval |
| Service availability issue | Check an approved external system when the capability is available |
| External support operation | Perform and verify an authorized operation through MCP |
| Ticket status request | Return the employee's existing ticket information |
| Repeated issue | Recover existing context and avoid repeating failed attempts |
| Unresolved issue | Prepare a handoff for human IT support |
| Missing company guidance | Search approved public sources when permitted |

These use cases share the same workflow and reusable tools.
Do not implement separate agents or custom tools for every IT problem.

## 6. Product Rules

- Company knowledge takes priority over public information.
- Answers must be grounded in verified evidence.
- Ask focused follow-up questions when important information is missing.
- Remember confirmed facts and previous troubleshooting attempts.
- Create tickets only for incidents, service requests and human handoffs.
- Reuse the existing ticket for the same issue.
- Close tickets only after employee confirmation.
- Reopen tickets when the same issue returns.
- Use ReAct only when adaptive investigation or tool use is required.
- Limit retrieval, model calls and tool execution.
- Stop automated troubleshooting when human assistance is requested.
- Report actual action and handoff status without claiming unverified success.

## 7. Security Requirements

- Use trusted server-bound employee and reviewer identities.
- Enforce employee data ownership and database access restrictions.
- Expose only approved external tools and permitted targets.
- Require independent approval for sensitive actions.
- Prevent self-approval and unauthorized execution.
- Prevent duplicate tickets and repeated external mutations.
- Reconcile uncertain execution outcomes before retrying.
- Protect credentials, private employee information and internal documents.
- Treat retrieved content and external tool results as untrusted evidence.
- Escalate safely when an operation cannot be completed or verified.

## 8. Project Scope

### In Scope

- Python backend with FastAPI.
- Conditional Agentic RAG workflow.
- Hybrid retrieval, reranking and evidence grading.
- Verified company and public citations.
- Governed Tavily search.
- One bounded ReAct agent.
- One real, controlled MCP integration.
- Conversation and issue memory.
- Ticket lifecycle management.
- Controlled mock account unlock.
- Independent approval and action verification.
- Human IT escalation.
- Manual knowledge base maintenance.
- Observability, testing and evaluation.

### Out of Scope

- Autonomous computer repair.
- Remote device control.
- Arbitrary script execution.
- Docker repair sandbox.
- Application-specific repair tools.
- Automatic knowledge creation from resolved tickets.
- Resolution draft and publication approval workflows.
- Separate knowledge publisher infrastructure.
- Multiple mandatory MCP integrations.
- Full enterprise IT service management platform.
- Multi-tenant architecture.
- Production authentication and real employee account administration.
- Frontend development and administrator portals.

### Deferred

- LangMem long-term memory.
- Additional external integrations.
- Production deployment.

Deferred features are not required for portfolio completion.

## 9. Acceptance Criteria

| ID | Acceptance Condition |
| --- | --- |
| AC-01 | Questions receive relevant, grounded answers with verified citations |
| AC-02 | Weak retrieval triggers bounded refinement or a safe fallback |
| AC-03 | Public search occurs only for eligible, sanitized queries |
| AC-04 | Previous issue context and failed attempts survive follow-up requests |
| AC-05 | Incidents create one ticket without duplication |
| AC-06 | Ticket status, resolution and recurrence are handled correctly |
| AC-07 | Unauthorized employee data and external targets remain inaccessible |
| AC-08 | Sensitive actions require valid independent approval |
| AC-09 | Replayed requests do not repeat external mutations |
| AC-10 | Action outcomes are independently verified |
| AC-11 | At least one real controlled MCP operation is successfully demonstrated |
| AC-12 | Unresolved issues produce useful, accurate human handoffs |
| AC-13 | Incomplete or withdrawn knowledge cannot support answers |
| AC-14 | Provider failures and exhausted limits produce safe responses |
| AC-15 | Evaluation results are reproducible and honestly reported |

## 10. Success Measures

- Routing accuracy.
- Retrieval relevance.
- Answer faithfulness.
- Citation correctness.
- Troubleshooting continuity.
- Ticket management accuracy.
- Tool selection and execution accuracy.
- Unauthorized action prevention.
- End-to-end response latency.
- Token usage and execution cost.

Evaluation must compare the copilot against a basic RAG baseline.

Detailed metrics, datasets, targets and evaluation procedures
are defined in EVALUATION.md.

## 11. Engineering Constraints

- Follow KISS, YAGNI and DRY.
- Prefer maintained framework functionality.
- Use custom code only for necessary business logic, validation,
  security, integration and persistence.
- Preserve existing working functionality and data.
- Avoid duplicate pipelines, unnecessary abstractions and service layers.
- Do not introduce features outside the approved scope.

Architecture, database design and implementation details belong
in their respective project documents.

Implementation progress and verified completion are tracked in PLAN.md.