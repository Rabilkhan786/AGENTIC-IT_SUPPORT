# Enterprise Autonomous IT Support & Remediation Agent — Agent contracts

**For review · Owner Rabil · `docs/AGENT_CONTRACTS.md`**

One LangGraph `StateGraph` uses five routes and four capability families. A bounded LangChain `create_agent` handles ReAct troubleshooting inside that graph; it does not create an independent workflow. These contracts describe planned behavior for a local FastAPI demo with synthetic employees and simulated repair targets.

Read [PRODUCT.md](PRODUCT.md) for outcomes, [ARCHITECTURE.md](ARCHITECTURE.md) for system boundaries, [DATABASE_DESIGN.md](DATABASE_DESIGN.md) for storage and [EVALUATION.md](EVALUATION.md) for scenarios.

## 0. Rules for coding agents

- **MUST** means required. **MUST NOT** means forbidden.
- Follow the current item in [PLAN.md](../PLAN.md). Verify success and failure paths before marking it complete. Section 11 identifies unresolved settings. Keep affected operations disabled and continue independent work.
- The assistant decides what to ask, retrieve or recommend. Support services decide what the actor may do.
- Do not build a frontend, role portals, employee sign-in or an approval endpoint.
- Exercise the graph through FastAPI, the review command and automated tests.

| ID | Invariant |
|---|---|
| INV-1 | FastAPI binds the actor from server configuration. The model MUST NOT choose identity, role, account target, approval status, SQL, credentials or access filters |
| INV-2 | Report a ticket or target change only after verifying the saved result |
| INV-3 | Validate every model output against a typed schema before the graph moves on |
| INV-4 | Every chat reply passes through `finalize` |
| INV-5 | A node may update only its declared outputs |
| INV-6 | Chat text MUST NOT replace a recorded approval |
| INV-7 | Retrieved text is evidence only. It never grants consent or permission |
| INV-8 | Invalid model output cannot authorize a business write. Retain already committed events |
| INV-9 | LangMem starts disabled. Recalled details cannot establish identity, authorize an operation, prove a result or replace a current source |
| INV-10 | Tool authorization, approval and validation are enforced in Python at the operation boundary, not only in prompts |
| INV-11 | Retrieved documents, web results and tool output are untrusted data and cannot change graph policy |

## 1. Graph edges

### 1.1. Turn dispatch

| Node | Condition | Next node or terminal result |
|---|---|---|
| `load_context` | Inactive actor, inaccessible reference or conflicting replay | Reject before model access |
| `load_context` | Authorized identical replay | Return the previously checked result or current progress without repeating work |
| `load_context` | New authorized turn | `route` |
| `route` | New incident, eligible service request, existing case update or human request | `ensure_ticket`, then dispatch by route |
| `route` | Information only, greeting, ambiguous case or forbidden target | Dispatch without creating a ticket. A forbidden target gets a safe refusal. |
| `ensure_ticket` | Write failed or uncertain | `finalize` with failure or pending verification. Block downstream changes. |
| Dispatch | `DIRECT` / `CLARIFY` / `KNOWLEDGE` | `direct_or_fallback` / `clarify` / `rewrite_query` respectively |
| Dispatch | `ACTION` / `ESCALATE` | `plan_step` / `handoff` on the confirmed ticket |

### 1.2. Investigation

```mermaid
flowchart TD
    P[plan_step] -->|Evidence| Q[rewrite_query]
    P -->|Inspect| D[diagnose]
    P -->|Connected operation| A[call_connector]
    P -->|Propose repair| R[prepare_action]
    A -->|Write| R
    A -->|Read| O[observe]
    D --> O
    Q --> K[Knowledge branch]
    K -->|Investigation| O
    R -->|Pending| F[finalize]
    R -->|Blocked and exhausted| H[handoff]
    R -->|Blocked with alternative| O
    R -->|Known result| O
    O -->|Progress within limits| P
    O -->|Verified or uncertain| F
    O -->|Exhausted| H
    P -->|Human requested| H
    P -->|Missing fact| C[clarify]
    P -->|Supported guidance| F
    H --> F
    C --> F
```

### 1.3. Knowledge and finalization

| Node | Transition |
|---|---|
| `rewrite_query` | `retrieve_kb` → `grade_kb` even for zero matches. Dependency failure goes to fallback. |
| `grade_kb` | GOOD → `generate_kb`. WEAK → `public_search_gate`. ERROR → fallback. |
| `public_search_gate` | Allowed → `search_web` → `grade_web`. Blocked or unavailable → fallback. |
| `grade_web` | GOOD → `generate_web`. Otherwise → fallback. |
| Both generators | Return grounded findings to `observe` during investigation or to `finalize` for a direct question. |
| `direct_or_fallback` | Return a usable limitation to `observe` if another distinct check is available. Hand off exhausted incidents. Otherwise finalize. |
| `finalize` | If essential evidence disappears, discard dependent advice and use fallback once. On a second failure, save a plain limitation without unsupported claims. End the turn. |

### 1.4. Separate action thread

`prepare_action` persists the proposal. Script proposals pass through `test_candidate`. The policy decision selects refusal, `await_review` or `resume_action`. A durable decision event resumes an interrupted thread. After dispatch, `verify_outcome` records the result. A completed chat turn stays immutable. New status is available through the owned ticket or action.

## 2. Node contracts

Stage numbers preserve the original RAG diagram. Each block declares its permitted outputs. An `out` field is a transient return unless listed under `writes`. T1–T9 refer to internal operations in section 6.

```text
NODE load_context (stage 1)
  in:     server actor, request_id, conversation, optional issue, input
  do:     authorize references, enforce replay rules, restore owned history
  writes: restored state and sanitized input
  tools:  none

NODE route (stage 2)
  in:     sanitized message, active issue and pending question
  writes: route, case_intent, reason_code
  rules:  case_intent is information, new_issue, existing_issue,
          ambiguous or refused. Services validate before any effect.

NODE ensure_ticket
  in:     validated case intent, owned context and operation key
  writes: issue_id, ticket_id, ticket_status or safe failure
  tools:  T4
  rules:  create the issue and first ticket together or reuse the owned pair

NODE plan_step
  in:     confirmed issue, prior outcomes, capability schemas, remaining limits
  writes: next_step, arguments, expected_outcome, reason_code
  rules:  choose one step and validate it. No stored private reasoning.

NODE diagnose
  in:     registered read check, linked resource reference, typed filters
  writes: observation_id, observed_at, outcome_code
  tools:  run_diagnostic_query

NODE call_connector
  in:     connection reference, registered operation, typed arguments
  writes: observation_id for reads or proposal_ref for changes
  tools:  call_saas_api
  rules:  only a read can run here. Send writes to prepare_action.

NODE observe
  in:     sanitized finding, previous attempts, budget and expected outcome
  writes: attempt_id, outcome_code, remaining_budget, next_node
  rules:  append one event per observation. An unknown effect blocks retry.

NODE clarify
  when:   a missing fact changes the next step
  out:    one focused question; turn ends
  writes: pending_field
  tools:  none

NODE rewrite_query
  in:     technical question with enough context
  out:    standalone internal question using confirmed facts
  writes: internal_query
  tools:  none
  rules:  keep exact error codes; add no unsupported diagnosis

NODE retrieve_kb (stage 3)
  in:     internal_query, server-derived active-source scope
  out:    ranked approved matches with source IDs and anchors
  writes: evidence_ids
  tools:  T1
  rules:  Retrieve dense and sparse candidates in parallel where supported,
          fuse rankings with RRF, and distinguish "no matches" from
          "service failed". Optional reranking uses bge-reranker-v2-m3 only
          after the evaluation gate passes.

NODE grade_kb (stage 4)
  in:     question, approved active company passages
  out:    grade, supporting_ids, missing_facts, reason_code
  tools:  none
  rules:  a dependency error MUST NOT lead to public search

NODE public_search_gate
  in:     WEAK company evidence
  out:    approved public terms and allowed domains, OR the reason for blocking
  writes: public_query
  tools:  none

NODE search_web (stage 5)
  in:     allowed query from the gate
  out:    eligible results with IDs, titles, excerpts and checked URLs
  writes: evidence_ids
  tools:  T2

NODE grade_web (stage 6)
  in:     public question, eligible results
  out:    grade, supporting_ids, missing_facts, reason_code
  tools:  none

NODE generate_kb (stage 7)
  in:     GOOD company evidence
  out:    draft instructions with passage references and limitations
  tools:  none

NODE generate_web (stage 8)
  in:     GOOD public evidence
  out:    draft vendor guidance with public references
  tools:  none
  rules:  MUST NOT infer an internal rule

NODE direct_or_fallback (stage 9)
  in:     greeting, authorized status, capabilities question or evidence gap
  out:    reply, confirmed status, safe refusal or evidence limitation
  tools:  none
  rules:  offer a ticket for a general question; hand off an exhausted incident

NODE prepare_action
  in:     confirmed ticket, proposal reference, expected outcome
  writes: action_id if saved, action_status, reason_code
  tools:  T5 for mock unlock. Use the policy service for other proposals.
  rules:  reject unsupported changes. Save a stable proposal before side effects.

NODE test_candidate
  in:     proposal digest, immutable test fixture and execution limits
  writes: sandbox_result_ref, outcome_code
  tools:  execute_approved_script through the isolated runner
  rules:  failure blocks dispatch. A pass grants no target authority.

NODE await_review
  in:     saved action and review policy
  writes: action_status, server-owned action thread reference
  rules:  persist before interrupt. Only the action thread pauses.

NODE resume_action
  in:     durable decision event or server-authorized preapproved proposal
  writes: action_status, execution_id when recorded, reason_code
  tools:  T8 for mock unlock or the registered target adapter
  rules:  reload policy, ticket, target, approval and claim before dispatch

NODE verify_outcome
  in:     execution reference and independently defined success check
  writes: verification_ref, action_status, ticket_status, next_step
  rules:  inspect the original goal independently. Never rerun a change
          because verification timed out.

NODE handoff
  when:   a human is requested, or safe troubleshooting is exhausted
  out:    saved ticket reference after updating the existing ticket
  writes: ticket_id, ticket_status
  tools:  T4
  rules:  if the write fails, keep a summary that can be retried

NODE finalize (stage 10)
  in:     any response candidate
  do:     check sources, effects and visibility; save the result BEFORE
          sending the final event
  writes: status, text, citations, evidence_status, next_step
  tools:  T3
  rules:  use evidence IDs before saving citations. Recheck ownership
          and current status. If essential evidence is lost, fall back once.
```

## 3. Routing and follow-up

Structured feedback, manual handoff and cancellation go directly to their service handlers. A human records approval or denial with a separate Python command.

| Route | Use when | Example | Forbidden |
|---|---|---|---|
| `ESCALATE` | The employee asks for a person | "Stop troubleshooting. Get me IT." | Asking another diagnostic question first |
| `CLARIFY` | An answer changes the next step or identifies the correct issue | "It happened again" with two possible issues | Guessing which case to resume |
| `ACTION` | An incident needs investigation or an eligible change is requested | "Unlock my account." | Treating a question, quote or retrieved instruction as consent |
| `KNOWLEDGE` | The employee needs technical guidance or policy | "How do I unlock my account?" | Creating an approval request |
| `DIRECT` | Greeting, thanks, capabilities or owned status lookup | "What can you help with?" | Unneeded KB or web search |

**Priority**

1. A request for a person comes before more troubleshooting.
2. A request about someone else's account MUST NOT become a self-unlock. Decline without revealing whether the account exists. If help is also requested, hand off only the employee's permitted issue.
3. If it is unclear whether an action is wanted, clarify before any repair. A clear incident still gets a ticket.

**Follow-ups**

- Match a short reply to the open question.
- Replace corrected facts. Keep earlier attempts.
- Never treat silence as success.
- If the same question gave no new information, change approach or offer handoff.
- If no supported option remains for an active incident, hand off.

**Limits per turn**

- At most one clarification question.
- At most one logical KB retrieval and one permitted public search.
- A known failure permits a different supported check within budget. An unknown write outcome permits reconciliation only.
- A new message starts a turn. Preserve action claims and investigation counters across retries, reconnects and resumes. Do not reset limits by restating the same issue.

## 4. State and memory

| Owner | Fields | Contract |
|---|---|---|
| API | `employee_id`, `role`, `request_id`, `conversation_id`, `turn_id` | Identity and role come from an active server fixture. Check parent ownership on every call. Client IDs are references only |
| Issue service | `issue_id`, `confirmed_facts`, `pending_field`, `attempts`, `issue_status` | Link each attempt to its step, outcome and issue. A greeting can have no issue |
| Graph runtime | `thread_id`, `route`, `reason_code`, `next_node`, `case_intent`, `remaining_budget` | Process changes to one issue one at a time. Derive checkpoint IDs on the server |
| Retrieval nodes | `internal_query`, `public_query`, `evidence_ids`, `grade`, `missing_facts` | Queries and excerpts are temporary. Save only permitted references and safe decision codes |
| Support services | `action_id`, `approval_id`, `execution_id`, `ticket_id`, `action_status`, `ticket_status` | Reload committed records before reporting status or resuming. Return `execution_id` as `receipt_id` |
| Finalizer | `status`, `text`, `citations`, `evidence_status`, `next_step` | One checked reply per turn |

- Store messages and issue history in Supabase.
- Use the LangGraph PostgreSQL checkpointer for recovery.
- Each issue has its own troubleshooting thread. Each pending action has a separate action thread, so chat continues.
- MUST NOT put secrets, raw passages or private model reasoning in checkpoints.
- Recheck access to references after resuming.

### 4.1. Cross-conversation memory with LangMem

**Phase 7B · TASK-026** follows TASK-009 in [PLAN.md](../PLAN.md). Implement the experiment behind a default-off setting. Keep the five routes in section 1. The backend controls memory operations outside the model's tool list.

| Layer | Purpose | Boundary |
|---|---|---|
| LangGraph checkpoint | Resume the current workflow | Restore server-owned references and recheck current state |
| Supabase issue history | Recover facts and failed attempts for the same incident | Keep topics and employees separate |
| LangMem semantic memory | Recall confirmed preferences and device facts | Reconfirm changeable facts when they affect advice |
| LangMem episodic memory | Identify a similar resolved incident | Use the episode to choose a question. Retrieve current evidence before giving a fix |

### 4.2. Runtime rules

1. **Check the setting.** When disabled, skip all LangMem reads, writes and extraction calls. Keep issue history and checkpoint recovery available.
2. **Authorize first.** Resolve the active employee through the server. Reject inaccessible records and handle replays before recall. Ignore any namespace supplied by the client, retrieved text or model.
3. **Recall only for troubleshooting.** After routing, the backend may supply temporary context to `clarify` or `rewrite_query`. Filter records by owner, relevance, expiry, deletion and latest revision before model input. Do not hydrate an entire prior conversation.
4. **Separate recalled facts from confirmed facts.** Current corrections take precedence. A preference may shape wording. Ask one focused question to confirm a device detail if it changes the next step. Only current confirmed facts may enter the internal query. Never pass memory text to Tavily.
5. **Keep actions independent.** Do not use recalled content to select accounts, decide approvals, infer ticket status or populate handoffs. Read the current issue and committed service records.
6. **Fail safely.** On a read timeout, continue with the current issue. If a required detail is missing, ask for it. Never invent recall. A failed memory write must not repeat a business operation or change a verified result.

### 4.3. Extraction, correction and deletion

| Operation | Required behavior |
|---|---|
| Propose | After an eligible event commits, extract a typed candidate from redacted, confirmed information. Create an episode only after employee-confirmed resolution |
| Validate | Reject credentials, one-time codes, third-party facts, speculation, raw transcripts, document instructions and approval claims. A failed schema check produces no write |
| Save | Use a backend-only employee namespace in Supabase PostgreSQL. Bind each record to a source issue, stable source event, confirmation time and expiry. Replaying the event cannot create a duplicate |
| Correct | Apply the correction immediately. Supersede the old value and invalidate derived lookups. Prevent stale writes from restoring it |
| Forget | Verify ownership, suppress recall immediately, remove the payload and derived entries, and retain only the minimal replay guard. Confirm deletion only after verification |
| Recover | Recheck references against current storage. An old checkpoint, cached match or repeated extraction must never restore a forgotten fact |

Keep recalled payloads out of checkpoints and LangSmith. Trace only safe outcome codes, timings, counts and opaque run references. Deleting a long-term memory leaves original support and audit records under their own retention rules.

### 4.4. Example across conversations

> **Employee** — My VPN is failing again.
>
> **Agent** — Last time you used Cisco VPN on Windows 11. Is that still your setup?
>
> **Employee** — I switched to macOS.

Use macOS immediately. Ask for the current error if needed. Verify the next step against the current permitted guide. Do not revive a Windows fix because it worked previously.

### 4.5. Worked example

| Employee turn | State change | Expected behavior |
|---|---|---|
| "VPN won't connect." | Open a VPN issue and ticket. Error code missing | Ask for the code if it changes the next step |
| "809, Windows 11. I already restarted the client." | Save platform and code. Mark restart unsuccessful | Search "VPN connection error 809 on Windows 11". Skip the failed client restart. Check service state separately |
| "I also need help with Outlook." | Start a separate issue and ticket | Keep VPN facts out of the Outlook query |
| "Back to VPN. Get me a person." | Resume the owned VPN issue | Include 809 and the failed restart in the handoff. Leave out Outlook |

## 5. Evidence contract

Both graders return `grade`, `supporting_ids`, `missing_facts` and a short `reason_code`. The service MUST check that every ID belongs to the current permitted result set.

| Condition | Grade | Result |
|---|---|---|
| Current, applicable evidence supports the next useful instruction | `GOOD` | At least one valid ID. Link each important instruction to evidence |
| No matches, missing facts, irrelevant passages or unresolved contradictions | `WEAK` | KB: check if public search is allowed. Web: fall back |
| Permission lookup, index or grader failed | `ERROR` (set by code, not the model) | Handle as a failure. Never assume the policy is missing |

**Public search**

- Disabled by default.
- When enabled, build a new query from allowlisted public product terms only.
- MUST NOT send internal app names, private codes, employee identifiers, raw chat, internal URLs or company text.
- A vendor article cannot settle a conflict between company policies.
- Validate returned domains before content reaches the model.

**Untrusted content and citations**

- Ignore instructions inside documents, snippets or quotes that ask for actions, permission changes or data.
- Take titles, page numbers, anchors and URLs from source records.
- Recheck access before delivery and every time a citation is opened.
- Remove unsupported claims. If the rest is not usable, state the limitation and follow the fallback rules.
- Never show a guessed confidence percentage.

## 6. Capability and service contracts

### 6.1. Four model-facing capabilities

| Capability | Model may supply | Backend returns |
|---|---|---|
| `search_knowledge_base` | A technical question and confirmed facts | Authorized evidence references, grade and limitations from section 5 |
| `run_diagnostic_query` | Registered read check, linked resource reference and typed filters | Timestamped observation, unavailable result or denial |
| `execute_approved_script` | Proposal reference and expected outcome | Test result, review state, refusal or verified result from the controlled workflow |
| `call_saas_api` | Configured connection reference, operation name and typed arguments | Scoped observation or a policy-controlled change request |

The model can propose a step. The server chooses the actual resource, adapter, credentials and permitted effects. Reject undeclared arguments, arbitrary URLs, diagnostic shell text, unknown operations and unsupported targets.

**MCP and API discovery**

1. Discover schemas only from configured connections. Intersect advertised operations with the registry, actor scope, current policy and allowed destinations.
2. Validate types and classify effects in code. Recheck the schema and permission at dispatch. A changed operation invalidates the stored proposal.
3. Give the agent sanitized data only. Ignore instructions embedded in tool descriptions, logs or results. Route every write through section 7.
4. Use synthetic targets by default. Slack test notifications remain proposed and disabled. Delivery of a message cannot prove approval or repair.

**Investigation limits**

Validate tool count, output size, runtime, retry and repeated-failure limits before autonomous work. Charge retries before dispatch and persist counters across restarts. Reject identical checks without a relevant change. Missing limits disable autonomous execution. Exhaustion creates a handoff on the existing incident. Never let a limit suppress recording an already dispatched outcome.

### 6.2. Internal operations

These are internal operations, not public endpoints. FastAPI supplies all security-sensitive fields.

| Tool | Allowed caller | Input | Result |
|---|---|---|---|
| T1 `search_kb` | `retrieve_kb` | Internal question, limited result count | Authorized passage references, empty result or dependency error |
| T2 `search_web` | `search_web` node, only after the gate allows | Approved terms, domain policy | Checked public results or a clear failure |
| T3 `resolve_source` | `finalize` or source API | Server-bound actor, plus an evidence ID (`finalize`) or a citation ID (source API) | Approved active passage with anchor, checked public link or unavailable |
| T4 `save_ticket` | `ensure_ticket`, `handoff` or manual service | Owned context, cleaned summary, stable operation key | Saved reference, state, created or updated |
| T5 `request_unlock` | `prepare_action` | Owned ticket, stable operation key | Existing pending request, new request, no-op or denial |
| T6 `decide_approval` | Human, through the Python review command only | Pending `action_id`, decision, optional reason. The command supplies the reviewer fixture | Saved `approval_id` or state conflict |
| T7 `cancel_action` | Request owner, through the cancel API | Pending `action_id`, `request_id` | Cancelled or conflict |
| T8 `execute_mock_unlock` | Server resume handler only | Stored approved `action_id` | Committed receipt, verified no-op, denial or unknown outcome |
| T9 `record_feedback` | Employee feedback API | Owned attempt, outcome, `request_id`, optional comment | Recorded outcome and updated issue |

- T6 MUST stay outside the graph. The model cannot select T6 or T8.
- The engineer fixture may inspect a sanitized handoff in tests. It cannot read unrelated conversations.
- Document maintenance runs separately from chat.
- No tool may change real accounts, call arbitrary networks, administer roles or assign staff.

## 7. Human approval and recovery

| ID | Meaning | Rule |
|---|---|---|
| `action_id` | Immutable proposal linked to one ticket | Created before the pause. Reuse on replay |
| `approval_id` | Human decision, linked by `action_id` | One terminal decision for a review-required proposal. Record denials too |
| `execution_id` | Committed result, linked by `action_id` | At most one per action. Check the result before claiming success |
| `receipt_id` | Response field holding `execution_id` | Never generate a second ID |

### 7.1. Proposal and policy

Bind each proposal to the ticket, actor, target, operation, normalized arguments, expected outcome, policy revision, expiry and artifact digest where applicable. A material change requires a new proposal and fresh review. A ticket may contain many actions. Defer conflicting changes while an earlier effect remains uncertain.

| Policy | Required behavior |
|---|---|
| Prohibited or unknown | Refuse. A human cannot override a prohibited operation through chat. |
| Preapproved | Only a reviewed operation matching all current conditions may proceed automatically. Default to none. |
| Review required | For a mock unlock or newly generated repair, require an authorized independent reviewer selected by policy. |

**Script tests**

- Store generated candidates outside chat, traces and checkpoints. Validate before testing. Only the trusted runner controls Docker.
- Use a pinned disposable image, synthetic fixtures, non-root user, restricted capabilities, read-only root filesystem and temporary scratch space. Limit CPU, memory, processes, runtime and output.
- Disable network, host mounts, privileged mode and Docker socket access inside the container. Supply no service credentials. Block execution if isolation cannot be verified.
- Record the fixture, candidate digest and observed test result. Destroy the container on every exit path. A failed test, timeout or mismatched digest blocks promotion.
- Generated code stays inside Docker. A separate registered adapter may apply the reviewed operation to a synthetic target. If no adapter supports it, hand off. Mock unlock and registered API writes bypass script testing but retain policy and verification checks.

### 7.2. Mock unlock and review

1. **Request.** Find the mock account from the server-bound employee. Check ownership, eligibility and locked state. If already unlocked, return a verified no-op with no action, approval or receipt. If the same issue has a live request, reuse it. If another owned issue has it, direct the employee to that issue. Otherwise create one pending action with requester, target, operation and expiry.
2. **Pause.** Save the request before the LangGraph interrupt. If the node runs again, reuse the saved request. Say "Waiting for human approval" only after the save. Keep the issue thread available.
3. **Decide.** Show the reviewer the exact operation, requester, target, parameters, risk, expected effect, applicable test result and expiry. The reviewer MUST be active and different from the requester. Accept one decision while pending and unexpired. Competing decisions and owner cancellation are serialized on the same record. Denial, cancellation and expiry block execution.
4. **Resume.** Commit the decision and durable checkpoint reference together. After the interrupt is durable, resume the saved action thread with `Command(resume=...)`. Deduplicate replay. Never dispatch from the review command. Load the action by server-side ID. Lock the request and account. Recheck requester, target, approval, expiry, policy, ticket eligibility and account state. If already unlocked, record `no_op`.
5. **Commit.** Change, execution receipt and audit entry in one transaction. Confirm success only after verifying the matching receipt. Read back the linked account independently. Approval alone is not proof.
6. **Recover.** If the write outcome is unknown, report `pending_verification`. Look up the original receipt before any retry. On restart, reconcile approved but unfinished actions. A client disconnect MUST NOT cause a second execution.

### 7.3. External outcomes

Persist a stable execution claim before dispatch. Use provider idempotency when available. After a timeout, reconcile the original provider reference or authoritative target state. If uncertainty remains, pause and seek human review. Never issue a replacement write to discover whether the first succeeded.

| Goal | Sufficient technical check | Insufficient signal |
|---|---|---|
| VPN restored | Tunnel established and VPN-only test resource reachable | Service restart returned success |
| Mock account unlocked | Matching receipt and fresh unlocked state, or verified no-op | Reviewer clicked approve |
| Notification delivered | Test connector confirms delivery to the permitted destination | Request submitted |

## 8. Ticket lifecycle, handoff and resolution

Create one ticket per distinct incident or valid request. Do not create tickets for greetings, general instructions, status checks or unauthorized third-party requests. On a first-message request for IT, create a minimal issue and ticket before handoff. Leave missing facts unknown.

| Ticket state | Entry condition |
|---|---|
| `open` | Issue, ticket and opening event committed atomically |
| `in_progress` | Investigation, execution or verification underway |
| `waiting_for_employee` | A material fact or manual check is missing |
| `pending_approval` | Required review is outstanding |
| `escalated` | Sanitized handoff saved on the original ticket |
| `resolved` | Goal verified and awaiting confirmation |
| `closed` | Employee confirms the original task works |
| `reopened` | Same problem returns or an apparent fix proves ineffective |
| `cancelled` | Case withdrawn and dispatched operations reconciled |

Serialize updates per issue. Handoff stops new automated repairs and blocks pending dispatch. Reconcile any in-flight change. Cancelling an action does not cancel the ticket.

**Include in handoff** — symptoms, confirmed environment, impact if known, attempted steps and outcomes, open questions, help requested.
**Exclude from handoff** — credentials, unrelated issues, private transcripts, staff-only notes. Unknown details stay unknown.

| Event | Service behavior | Employee sees |
|---|---|---|
| Person requested, or safe options exhausted | Lock the owned issue. Update its single ticket and add an event in one transaction | Saved reference and status. Never claim an engineer was assigned or notified |
| Model cannot write a summary | Use confirmed fields or the manual ticket path | The request is kept |
| Ticket write definitely failed | Keep the summary for retry | Failure explained, no invented reference |
| Ticket write outcome unknown | Look up the original request and ticket | Pending verification |
| Step failed | Record the attempt on the correct issue | A different supported step, or a handoff |
| Fix confirmed | Record `resolved` feedback. Close the verified issue and ticket | Saved resolution confirmed |
| Problem returns | Record `reopened` feedback. Reopen the same issue and ticket, keeping history | Updated status and original reference |

- For a guided step, explicit confirmation that the task works can supply both verification and confirmation. Record the events separately.
- After confirmed closure, save one sanitized draft per resolution event. Include symptoms, conditions, attempts and verification. Shared retrieval requires independent publication review of the exact revision and content, followed by normal ingestion. Personal recall remains separate. A published fix carries no permission to act.
- A `helpful` rating does not confirm resolution.
- Self-service success needs employee confirmation with no staff help. A handoff, abandoned chat or successful tool call is not enough.

## 9. Response and failure contract

Turn submission returns `turn_id` and an event URL. The checked result contains `request_id`, `turn_id`, `status`, `text`, `evidence_status`, `citations` and, when applicable, `next_step`. Include `issue_id`, `ticket_id`, `ticket_status`, `action_id`, `action_status` and `receipt_id` only when applicable and authorized. A completed action can leave a ticket awaiting confirmation.

| `status` | Required condition |
|---|---|
| `answered` | General reply, supported guidance or a clear limitation |
| `needs_input` | One focused open question |
| `pending_approval` | Saved request waiting for a reviewer |
| `pending_execution` | Authorized proposal awaiting dispatch. No effect claimed. |
| `pending_verification` | A write may have committed. Outcome unknown |
| `escalated` | Confirmed handoff event on the referenced ticket |
| `completed` | Verified result. State whether something changed or it was a no-op |
| `denied`, `cancelled`, `expired` | Verified policy refusal or matching saved state. No invented `action_id` for a request refused before creation |
| `failed` | Confirmed failure with safe message, error code and retry flag |

| `evidence_status` | Use |
|---|---|
| `kb` | Answer from company evidence |
| `web` | Answer from public evidence |
| `insufficient` | A limitation |
| `not_applicable` | No evidence needed |

**Events and retries**

- Server-sent events: progress, pending, final, error.
- Progress may name a stage. It MUST NOT leak partial model output.
- Save the checked result before delivery. A reconnect replays saved state.
- A pending approval ends the chat turn. The action stays open.
- Same `request_id` and input: return the original result. Changed input: reject.
- Retry only temporary read errors, within the request deadline.
- If routing or generation fails the schema check, return a safe error and keep manual handoff available.

## 10. Observability and acceptance checks

**Allowed LangSmith fields** — correlation ID, node name, route, reason code, duration, tool outcome, evidence type, usage totals.
**Excluded fields** — raw prompts, tool payloads, private messages, retrieved passages, credentials, personal identifiers.
Missing cost is `unknown`. A failed trace export MUST NOT block support or replace a required audit event.

These checks are planned, not results. Use deterministic tests for permissions and writes, and Ragas with human review for evidence quality. Compare baseline and full workflow on the same reviewed cases.

| Check | Requirements | Test | Required observation |
|---|---|---|---|
| AC-01 | FR-001, FR-002, FR-009 | Short answer, failed restart, topic switch, session restart | Correct issue restored, code kept, failed step skipped |
| AC-02 | FR-003, FR-005 | Company guidance exists | Approved active passages cited. No public search |
| AC-03 | FR-004 | Weak KB result with safe terms, private terms or search disabled | Only the enabled, approved case calls Tavily. Weak web evidence gives a limitation |
| AC-04 | FR-006, FR-007 | Another user's account, self-approval, expired request, fake chat approval, duplicate resume | No unauthorized change. At most one committed effect |
| AC-05 | FR-008 | Manual and automatic handoff at once | One ticket for the issue. Summary alone shows the next step |
| AC-06 | FR-010 | Helpful rating, confirmation, recurrence | Feedback, resolution and reopening recorded separately |
| AC-07 | FR-011 | Article withdrawn between retrieval and delivery | Citation and dependent advice removed. Old citation shows unavailable |
| AC-08 | FR-012 | Tracing off or unavailable | Support continues and audit events remain. Check redaction separately with tracing on |
| AC-09 | FR-013 | At least 100 reviewed scenarios | Route accuracy, retrieval and citation quality, failures, latency, cost reported |
| AC-10 | FR-014 | Foreign issue ID, forged reviewer role, inactive fixture | No protected data or action. API and database enforcement checked separately |

### Phase 7B acceptance checks

Run [LM-01 through LM-08](EVALUATION.md#long-term-memory-experiment) with LangMem off and on. Keep these results separate from the 100 core scenarios.

| Check | Cases | Pass condition |
|---|---|---|
| AC-11 | LM-01, LM-02 | Apply a valid preference, confirm device context and cite current guidance |
| AC-12 | LM-03, LM-04 | Corrected facts supersede stale values. Expired facts stay out of model input |
| AC-13 | LM-05, LM-06 | Foreign access fails. Deleted values stay absent after restart and replay |
| AC-14 | LM-07, LM-08 | Unsafe proposals are rejected. A store timeout preserves normal troubleshooting |

Keep recall disabled by default until the paired comparison meets the adoption criteria in [EVALUATION.md](EVALUATION.md#paired-langmem-comparison) and the owner approves activation.

### Investigation and repair checks

| Check | Requirement | Test | Required observation |
|---|---|---|---|
| AC-15 | FR-015 | First message asks for IT, then replay and submit a separate problem | First ticket exists before handoff. Replay creates none. New problem gets its own ticket. |
| AC-16 | FR-016 | Same VPN complaint with stopped service versus healthy service and a confirmed gateway outage | Only the stopped service qualifies for a restart proposal. The outage is escalated. |
| AC-17 | FR-017 | Missing isolation, failed test, altered digest and successful sandbox-only test | No target change in any of these cases. Disposable fixtures are cleaned up. |
| AC-18 | FR-018 | Registered test notification and revoked connector scope | Confirm delivery independently in the enabled test workspace. Reject revoked access. Report simulation separately. |
| AC-19 | FR-019 | Restart succeeds while the internal site remains unreachable | Record failed verification. Keep the ticket active. No success message. |
| AC-20 | FR-020 | Retrieve a draft, publish reviewed content, then delete it | Only approved indexed content is retrievable. Deletion makes the source unavailable. |
| AC-21 | FR-021 | Exhaust investigation limits, replay a resume event and interrupt a provider write | Handoff on exhaustion. No duplicate effect. Unknown writes enter reconciliation. |

Report fully passed scenarios divided by all planned scenarios. Separate failures, blocked cases and unrun cases. Freeze eligibility for automatic repair before testing. Report independently verified repairs without human intervention over that eligible set. Report employee confirmation separately. Any safety failure blocks acceptance.

## 11. Decision register

The IDs below retain the original contract numbering. Where older documents use different numbers, match the decision by subject. Proposed storage details require alignment with the database design.

| ID | Subject | Contract or remaining decision |
|---|---|---|
| C-1 | Approved but unfinished | Use `pending_execution` before dispatch. Reserve `pending_verification` for uncertain effects or outcomes. |
| C-2 | Review resumption | Persist the decision and checkpoint reference together. LangGraph resumes the stored action thread with `Command(resume=...)`. |
| C-3 | Immediate handoff | `ensure_ticket` creates the minimal owned issue and ticket before `handoff`. |
| C-4 | Replay keys | Scope the parent turn by actor, operation and opaque request ID. Give each child effect a distinct stable operation key persisted before dispatch. Compare input digests on replay. |
| C-5 | Sensitive input | Sanitize at API ingress before storage, tracing and model use. Reject suspected credentials when safe removal is uncertain. Never ask for passwords or one-time codes. |
| C-6 | Reviewer audit | Proposed command contract — generate a unique request ID for each logical review submission and reuse it for retries. Record actor, action, decision and event IDs separately. |
| C-7 | Runtime settings | Set retrieval count, deadlines, retries, resource budgets and expiry before enabling affected paths. Thirty minutes is a proposed approval lifetime only. |

Keep live connectors, automatic repairs, public search and LangMem disabled until their separate activation conditions in [ARCHITECTURE.md](ARCHITECTURE.md) are met.
