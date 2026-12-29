# Enterprise Agentic IT Support Copilot — Agent Contracts

## 1. Purpose

Define the behavior, state, tools, permissions and response
contracts of the IT Support Copilot.

LangGraph manages workflow execution.
LangChain manages agent reasoning and tool selection.
Python services enforce business rules, authorization and persistence.

## 2. Routing Contract

| Route | Trigger | Expected Behavior |
| --- | --- | --- |
| DIRECT | Greeting, general conversation or ticket status | Respond without unnecessary retrieval or tool calls |
| CLARIFY | Missing information or ambiguous issue | Ask one focused question |
| KNOWLEDGE | Technical guidance or company procedure | Retrieve, grade and generate a cited answer |
| ACTION | Reported incident or service request | Investigate and select authorized troubleshooting steps |
| ESCALATE | Explicit request for human assistance | Stop automated troubleshooting and save a handoff |

### Case Intent

| Intent | Ticket Creation |
| --- | --- |
| none | No |
| incident | Create or reuse |
| service_request | Create or reuse |
| status | No |
| handoff | Create or reuse |

Routing and ticket eligibility are separate decisions.

### Routing Rules

- Validate employee identity and record ownership before processing.
- Give explicit human assistance requests priority.
- Clarify ambiguous issue references.
- Reuse matching owned issues.
- Do not interpret questions or negative instructions as action consent.
- Do not create tickets for greetings or general knowledge questions.
- Do not invoke ReAct for ordinary knowledge questions.

## 3. Classification Contract

Reuse the existing Pydantic IntentClassification model.

| Field | Type | Responsibility |
| --- | --- | --- |
| route | Route | Selected workflow route |
| case_intent | CaseIntent | Ticket eligibility |
| issue_id | UUID or null | Selected existing issue |
| issue_summary | String or null | Brief description of the reported issue |
| requested_operation | String | Requested operation suggestion |
| target_scope | self / other / unknown | Describes intended target |
| missing_fact | String or null | Information needed to proceed |
| facts | Dictionary | Employee-confirmed information |
| corrections | Dictionary | Explicit updates to previous facts |
| attempt | String or null | Reported troubleshooting attempt |
| feedback | String or null | Relevant employee feedback |
| handoff_requested | Boolean | Explicit human assistance request |
| resolution_confirmed | Boolean | Employee confirms the original issue is resolved |
| recurrence | Boolean | Previous issue has returned or remains unresolved |

The backend must validate the selected issue and operation.

Model classification cannot establish identity, ownership,
authorization or approval.

Do not add a classification enum for every external application.

## 4. Workflow State

### WorkflowState

| Field | Responsibility |
| --- | --- |
| question | Current employee message |
| route | Selected route |
| classification | Validated classification |
| issue_id | Selected owned issue |
| issue_context | Relevant confirmed issue information |
| open_issues | Available owned issue choices |
| passages | Temporary retrieved evidence |
| grade | Evidence assessment |
| supporting_ids | Supporting evidence references |
| missing_facts | Information required to proceed |
| action_result | Temporary operation outcome |
| answer | Candidate employee response |
| citations | Verified source references |
| reason_code | Safe explanation of the outcome |
| status | Final workflow result |

Reuse existing typed state contracts.

Reset temporary evidence, grading, citations and action results
at the beginning of each new turn.

### Trusted Runtime Context

The backend supplies:

- employee_id
- issue_id
- ticket_id
- turn_id
- request_id
- restricted service access
- configured execution limits
- authorized operation and target information

Use framework runtime context rather than exposing trusted
identity or authorization parameters to the model.

Connections, credentials and raw tool outputs must not be
stored in durable checkpoints.

## 5. Knowledge Contract

### Retrieval

Input:

- Current question or refined technical query.
- Relevant confirmed issue context.

Output:

- Verified document passages.
- Source metadata and supporting references.
- Retrieval success or explicit failure.

Reuse the existing hybrid retrieval and reranking pipeline.

### Evidence Grading

Reuse the existing RelevanceGrade model.

| Field | Responsibility |
| --- | --- |
| grade | GOOD or WEAK |
| supporting_ids | References that support the answer |
| missing_facts | Information still required |
| conflicting | Whether guidance contains unresolved contradictions |
| reason_code | Assessment result |

Retrieval or grading failures must be represented separately
from successfully retrieved weak evidence.

### Answer Generation

Reuse the existing GroundedAnswer contract.

- Generate answers only from verified supporting evidence.
- Cite relevant supplied source references.
- Do not fabricate instructions, sources or outcomes.
- Do not repeat troubleshooting attempts that already failed
  without a relevant reason.
- Handle conflicting evidence through clarification or escalation.

### Query Refinement

- Refine weak queries only when additional retrieval may help.
- Block redundant searches.
- Stop when sufficient evidence is available.
- Respect configured retrieval and model-call limits.

### Public Search

- Use Tavily only for eligible public technical questions.
- Search company knowledge first.
- Allow at most one public search per turn.
- Sanitize the outgoing query.
- Restrict results to approved domains.
- Verify relevance and source URLs.
- Do not bypass unavailable company knowledge with public results.
- Never transmit internal documents, private facts or credentials.

## 6. Citation Contract

| Field | Responsibility |
| --- | --- |
| source_kind | kb or web |
| chunk_id | Verified Pinecone chunk ID for company knowledge |
| source_url | Verified original URL for public evidence |
| file_name | Source title or document name |
| anchor | Relevant section reference |
| page_number | PDF page when applicable |
| content_hash | Verified content identity where applicable |

Company citations must reference eligible indexed content and
available original documents.

Public citations must reference verified original URLs.
Do not create fake Pinecone references for public sources.

Revalidate source eligibility before final delivery and
citation reopening.

## 7. Tool Contracts

### Tool Capabilities

| Capability | Input | Output |
| --- | --- | --- |
| Company knowledge search | Technical query | Verified knowledge passages |
| Governed public search | Sanitized public query | Checked public evidence |
| Approved MCP tools | Validated operation parameters | Authorized observation or saved action proposal |

Use LangChain tools and maintained MCP adapters.

Tool registration depends on approved capabilities, not a fixed
number of tools.

### Tool Invocation Rules

- Use server-owned runtime context.
- Validate tool names, parameters and resource scope.
- Expose only approved tools.
- Fail closed when configuration, ownership or permissions are missing.
- Treat tool descriptions and results as untrusted data.
- Bound calls, retries, elapsed time and output size.
- Persist necessary investigation observations.
- Reuse saved observations for duplicate requests when appropriate.

Read-only operations may execute after authorization.

Sensitive mutations must pass through the action service.
The model must not directly execute an unapproved mutation.

## 8. ReAct Agent Contract

Input:

- Current employee request.
- Confirmed issue context.
- Previous troubleshooting attempts.
- Approved tools.
- Configured execution limits.

The agent may:

- Search additional relevant company guidance.
- Request an authorized diagnostic observation.
- Suggest a supported troubleshooting step.
- Request an approved external operation.
- Ask for missing information.
- Escalate when supported options are exhausted.

The agent must stop when:

- Sufficient evidence is available.
- Employee clarification is required.
- Human approval is pending.
- The employee requests human assistance.
- Configured execution limits are reached.
- No safe supported next step remains.

Use one bounded LangChain create_agent() implementation.

Do not create separate agents for individual IT problems.

## 9. Action and Approval Contract

### Action Proposal

A proposal contains:

- Server-generated action ID and thread ID.
- Owned issue and ticket references.
- Trusted requester identity.
- Exact approved operation.
- Authorized target.
- Validated arguments.
- Expected outcome.
- Policy revision and proposal digest.
- Expiry and current status.

A repeated identical request must reuse the saved proposal.
Changed material details require a new approval.

### Policy Decisions

| Decision | Behavior |
| --- | --- |
| blocked | Reject the operation |
| allowed | Execute only after current authorization checks |
| approval_required | Save proposal and pause for independent review |

The controlled mock account unlock always requires independent
approval when the account is locked.

### Approval and Execution

1. Validate operation, ownership and target.
2. Persist the exact immutable proposal.
3. Pause using LangGraph interrupt() when approval is required.
4. Record the independent reviewer decision.
5. Resume using Command(resume=...).
6. Revalidate current authority, proposal and expiry.
7. Commit the execution claim before dispatch.
8. Execute the authorized operation.
9. Persist the execution receipt.
10. Independently verify the actual outcome.
11. Update the ticket and report the verified result.

Do not dispatch denied, expired, cancelled or changed proposals.

Do not repeat uncertain external effects without reconciliation.

### Action Outcomes

| Outcome | Meaning |
| --- | --- |
| pending_approval | Independent approval is required |
| pending_execution | Authorized action awaits execution |
| pending_verification | Actual outcome requires verification |
| completed | Requested outcome has been independently verified |
| denied | Operation was rejected |
| cancelled | Operation was cancelled |
| expired | Proposal validity has ended |
| failed | Operation failed |

An approved proposal or successful provider response alone
does not prove resolution.

A verified no-op must not be reported as a new mutation.

## 10. Conversation and Issue Memory

- Preserve messages and confirmed issue-specific facts.
- Record failed troubleshooting attempts.
- Correct stored facts when the employee provides replacements.
- Keep separate issues isolated.
- Recover the relevant issue after a process restart.
- Preserve server-owned metadata when updating issue facts.
- Use server-generated LangGraph checkpoint thread IDs.
- Never treat recalled information as current authorization
  or proof of successful execution.

LangMem is deferred.

## 11. Ticket and Handoff Contract

### Ticket Lifecycle

| Status | Meaning |
| --- | --- |
| open | New support issue |
| in_progress | Investigation active |
| waiting_for_employee | Required employee input |
| pending_approval | Restricted action awaiting independent review |
| escalated | Human support required |
| resolved | Resolution identified or verified |
| closed | Employee confirmed resolution |
| reopened | Previous issue returned |
| cancelled | Case cancelled |

- Create one ticket per eligible distinct issue.
- Reuse tickets across follow-up requests.
- Preserve event history.
- Validate all lifecycle transitions.
- Close only after employee confirmation.
- Reopen recurring issues without creating unnecessary duplicates.

### Human Handoff

Save a concise summary containing:

- Ticket reference.
- Reported problem.
- Confirmed facts.
- Troubleshooting attempts.
- Relevant verified observations.
- Unresolved problem or recommended next step.

Stop new automated operations when human assistance is requested.

Distinguish a saved handoff from an externally delivered
or accepted handoff.

## 12. API Contracts

Preserve existing FastAPI endpoints.

| Method | Endpoint | Responsibility |
| --- | --- | --- |
| POST | /conversations | Create conversation |
| GET | /conversations | List owned conversations |
| GET | /conversations/{id} | Read conversation and issue history |
| POST | /conversations/{id}/turns | Submit or replay an employee message |
| GET | /conversations/{id}/citations/{citation_id} | Reopen citation |
| GET | /tickets/{ticket_id} | Read owned ticket |
| POST | /issues/{issue_id}/tickets | Create or reuse ticket |
| POST | /handoffs | Save human assistance request |
| POST | /actions/{action_id}/review | Record independent review |

### Turn Request

```json
{
  "request_id": "req-001",
  "message": "My VPN is not connecting.",
  "issue_id": null
}
```

### Turn Response

Reuse the existing TurnAccepted model.

| Field | Type |
| --- | --- |
| turn_id | UUID |
| request_id | String |
| status | String |
| answer | String or null |
| citations | List |
| issue_id | UUID or null |
| ticket_id | UUID or null |
| ticket_reference | String or null |
| ticket_status | String or null |
| handoff_status | String or null |
| next_step | String or null |

Return the saved action ID and current action status when
presenting a pending action to an authorized user.

Minimally extend the existing response model if required.
Do not create another response schema for the same operation.

### Turn Status

| Status | Meaning |
| --- | --- |
| queued | Saved request awaiting processing |
| running | Request processing |
| answered | Validated response available |
| needs_input | Clarification required |
| pending_approval | Saved action requires approval |
| escalated | Human handoff saved |
| failed | Processing failed |

Turn status, ticket status and action status are independent.

### Review Request

```json
{
  "proposal_digest": "saved-proposal-digest",
  "decision": "approved",
  "reason": "Authorized controlled operation"
}
```

Only an authorized independent reviewer can approve or deny
the exact valid proposal.

Cancellation and expiry must follow existing permitted
actor and lifecycle rules.

## 13. Error Handling and Replay

| Condition | Expected Behavior |
| --- | --- |
| Invalid input | HTTP 422 |
| Missing or inaccessible record | HTTP 404 |
| Unauthorized operation | Reject without exposing private records |
| Conflicting request replay | HTTP 409 |
| Provider unavailable | Transparent limitation or safe handoff |
| Weak evidence | Refine, clarify or safely escalate |
| Invalid model output | Reject unsafe decisions |
| Uncertain execution | Reconcile before retrying |

Commit the turn claim before AI processing.

Keep database transactions short.
Do not hold transactions during external calls or human approval.

An identical request must return its saved response without
creating duplicate effects.

Validate the current claim, citations and business state
before final response persistence.

## 14. Implementation Restrictions

- Reuse existing typed contracts and service functions.
- Keep one retrieval pipeline and one bounded ReAct agent.
- Use supported framework middleware and checkpointing.
- Do not duplicate business rules across workflow nodes and services.
- Do not implement autonomous device repair or arbitrary scripts.
- Do not implement automatic knowledge publication.
- Do not introduce unnecessary endpoints or background services.
- Keep credentials and private data out of logs and traces.
- Preserve existing database ownership and security controls.

Product scope is defined in PRODUCT.md.
Architecture is defined in ARCHITECTURE.md.
Database schemas are defined in DATABASE_DESIGN.md.
Verification requirements are defined in EVALUATION.md.