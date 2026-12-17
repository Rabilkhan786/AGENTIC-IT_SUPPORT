# Enterprise Autonomous IT Support & Remediation Agent

**Product proposal for review · Owner Rabil**

## 1. Summary

An employee reports a problem once. The agent opens a ticket, investigates the cause and either performs a permitted repair, guides the employee or hands the case to IT. The employee can return later and see what happened and who needs to act next.

One Python agent uses LangGraph to choose the next step from the evidence it receives. A new symptom can lead to a new combination of existing capabilities. If a required operation is unavailable, the agent explains the limitation and offers a supported alternative.

The portfolio demo uses synthetic data for one fictional employer. FastAPI and Python commands expose the workflow. Device, VPN, mailbox and account changes affect test fixtures only. The proposed live integration is limited to a dedicated Slack test workspace.

## 2. The problem

These are hypotheses to test. No time or cost savings have been measured.

| What goes wrong | What the agent does | How we check it |
| --- | --- | --- |
| Employees find conflicting fixes | Checks current company guidance first | The cited passage supports the recommended step |
| An employee has to repeat the problem | Restores confirmed facts and previous attempts | The next turn skips known questions and failed fixes |
| An engineer receives only “VPN broken” | Adds findings and attempts to the existing ticket | IT can continue from the summary alone |
| A repair command succeeds but the problem remains | Tests the employee’s original goal independently | A failed check keeps the ticket open |
| A request sounds complete while approval is pending | Reads the saved action status | Approval and execution are reported separately |
| An unfamiliar error has no dedicated workflow | Chooses checks from available capabilities | A held-out case ends in a verified fix or an appropriate handoff |

## 3. Demo cases

| Case | What it demonstrates |
| --- | --- |
| VPN connection failure | Compare a stopped test service with a network outage. Only the first warrants a restart. |
| Email app not syncing | Check mailbox health, grade evidence and guide the employee when the local client is inaccessible. |
| Locked mock account | Distinguish instructions from an action request. Pause for independent approval and resume safely. |
| Unfamiliar software error | Use a new combination of known checks without adding an app-specific function. Escalate if the evidence is insufficient. |

## 4. Demo identities and access

The backend supplies synthetic identities for permission tests. The employee cannot change identity by typing a name or role in chat.

| Demo identity | Purpose | Access boundary |
| --- | --- | --- |
| Employee | Report issues, request repairs and confirm outcomes | Own cases, approved active company documents and linked test resources |
| IT support engineer | Test whether the saved ticket is sufficient for handoff | Only the sanitized handoff supplied to the test |
| Independent reviewer | Approve or deny a pending operation through a separate Python command | Cannot approve a personal request or browse employee conversations |

Use a second employee fixture to test cross-user isolation. The reviewer is a human using a separate test identity. These checks demonstrate authorization logic. They do not establish real-world identity.

## 5. How it works

### 5.1 From first report to resolution

> **Employee** — My VPN keeps failing.
>
> **Agent** — I opened ticket IT-1042. What error do you see?
>
> **Employee** — Error 809 on Windows 11. I already restarted the app.
>
> **Agent** — The check shows the VPN background service has stopped. The company VPN guide recommends restarting it under “Service recovery”. I’ll try that on your demo device.
>
> **Agent** — The service restarted. The VPN tunnel is up and the internal test site responds through it. Can you open the site now?
>
> **Employee** — Yes, it works.
>
> **Agent** — I closed IT-1042 and recorded the fix.

This fictional example assumes the demo policy permits the restart. The error code alone cannot establish the cause. If the service is healthy, the agent checks other evidence. If the employee asks for a person, it stops automated repairs and prepares the same ticket for IT.

**One ticket per distinct issue**

- Open a ticket when the employee reports a problem or makes a valid service request. “Get me IT” opens a ticket even when details are missing.
- Reuse the ticket for follow-ups, retries, approvals and handoff. Ask which issue the employee means if several match.
- Greetings, general instructions and status checks create no new ticket. Reject unauthorized requests without revealing another employee’s information.
- If saving fails, preserve the summary for retry. Confirm the saved ticket before showing its number or attempting a repair. Reconcile uncertain writes before retrying.

| Ticket state | What the employee can expect |
| --- | --- |
| Open | The report is saved. |
| In progress | The agent is investigating, executing an allowed change or verifying the result. |
| Waiting for employee | A detail or a manual check is needed. |
| Pending approval | A designated reviewer must decide before the change can proceed. |
| Escalated | The saved handoff includes symptoms, environment, evidence, attempts, unanswered questions and suggested team. Report delivery only if confirmed. |
| Resolved | The outcome check passed. Employee confirmation is still needed for closure. |
| Closed | The employee confirmed the original problem is solved. |
| Reopened | The same problem returned. Earlier evidence and attempts remain available. |
| Cancelled | The request was withdrawn. Preserve the history and reconcile any operation already in progress. |

### 5.2 Account unlock

| Employee says | Agent does |
| --- | --- |
| “How do I unlock my account?” | Explains the procedure with a citation. Creates no request. |
| “Unlock my account.” | Checks ownership and lock status. If eligible, links the request to the ticket and reports that approval is pending. |
| “My manager said yes.” | Reads the saved status. Chat cannot replace a reviewer decision. |
| “Unlock my colleague’s account.” | Declines without revealing account details or creating a request. |

LangGraph pauses the action while the employee can continue chatting. A human reviewer inspects the exact request outside the chat and approves or denies it.

After approval, report “Approved, awaiting execution” until the backend resumes the action. Recheck eligibility, target and approval validity before execution. The backend executes the mock unlock once and verifies the recorded result before reporting success.

- If the account is already unlocked, report that no change was needed.
- If the request is denied, cancelled or expired, make no change.
- If the outcome is uncertain, report “Verification pending” and check the original receipt.

### 5.3 When company guidance is insufficient

Search approved active company documents in Pinecone first using the dense and sparse indexes, fuse candidates with RRF, and evaluate `bge-reranker-v2-m3` against the dense baseline before enabling it. Grade the retrieved passages for relevance and completeness. Every authenticated, active employee may use the same approved knowledge base; document roles do not filter retrieval.

Original PDF, DOCX, Markdown and TXT files remain in private Supabase Storage. PostgreSQL tracks document metadata, revisions, chunk references and citation references. Pinecone stores chunk text, dense and sparse vectors, and retrieval metadata. Retired or withdrawn revisions are excluded before model input and citation.

Public web search through Tavily is off by default. When enabled, only approved public product terms and domains are allowed. A private payroll error stays internal. A failed company search is a service failure and cannot authorize web fallback.

If neither source supports an answer, explain what is missing. Offer human help for an unanswered general question. Prepare a handoff on the existing ticket when the employee requests a person or an active incident has no supported next step.

### 5.4 Returning to a previous issue

If an employee switches from VPN to email, keep the incidents separate. When the employee returns to VPN, restore the error code and previous attempts. Ask which issue they mean if more than one matches.

A helpful rating alone does not close an issue. Close the ticket only after verification and employee confirmation. For guided steps, the employee’s explicit report that the original task works can provide both. Preserve earlier attempts if the problem returns.

### 5.5 Remembering useful details across conversations

Phase 7B (TASK-026) tests LangMem after ordinary issue history works. Cross-conversation recall starts disabled. When enabled, the assistant can remember a confirmed preference, a device fact or a sanitized summary of a resolved incident.

**Employee** — “My VPN is failing again.”

**Agent** — “Last time you used Cisco VPN on Windows 11. Is that still your setup?”

**Employee** — “I switched to macOS.”

Use the correction immediately and in future conversations. Recheck current guides before suggesting a fix. Employees can correct or forget their own remembered details. Forgetting a memory does not erase the original ticket or audit history.

If recall is unavailable, continue from the current issue and ask only for missing details. Never use a remembered fact to establish identity, grant permission or approve an action.

### 5.6 How the agent investigates unfamiliar problems

The agent selects a capability, observes the result and revises its plan. It can skip unnecessary checks. Stop when the goal is met, the employee requests IT, there is no supported next step or the investigation reaches its configured limit.

| Capability | What it can do | Boundary |
| --- | --- | --- |
| `search_knowledge_base` | Retrieve current guides and reviewed resolutions | Use approved active sources. Apply the separate web fallback rules in section 5.3. |
| `run_diagnostic_query` | Inspect service state, logs and connectivity, then repeat checks to verify a result | Only approved read-only queries on linked resources |
| `execute_approved_script` | Test a proposed repair in disposable Docker fixtures and apply an authorized repair to the separate demo target | No host or employee device access. A passing sandbox test never authorizes a change. |
| `call_saas_api` | Discover and invoke available operations through MCP or a configured API | Only permitted operations, destinations and parameters. Apply the same write policy as for scripts. |

These four capabilities describe what the agent can request. The backend owns ticket updates, permission checks, approval decisions and audit history. New systems may still require a connector.

### 5.7 Who can authorize a change

- **Permitted** — A previously reviewed low-risk repair can run automatically when its conditions match.
- **Approval required** — A new generated repair requires IT review before target execution. The mock unlock always requires an independent reviewer. Policy selects the manager, IT reviewer or resource owner for other requests.
- **Blocked** — Unsupported, prohibited or unverified requests cannot run. A reviewer cannot override a prohibition through chat.

Show the reviewer the exact change, target, expected effect and test result. A changed proposal requires a fresh decision. Record each action separately under its ticket. If the result is unknown, check the original execution record before considering another attempt.

### 5.8 Learning from a repair

After confirmed resolution, save a sanitized draft with symptoms, required conditions, attempted steps and the verification result. A reviewer must approve publication before the draft enters shared search. The next case must satisfy current policy even if the same fix worked before.

## 6. Safety and privacy

- Separate Docker tests from the demo target. Use disposable, resource-limited containers without host mounts, Docker socket access, production secrets or default network access. Block execution if isolation checks fail.
- Keep the live test connector separate from simulated repairs. Send only approved synthetic fields. A notification cannot authorize a change.
- Never ask for passwords or one-time codes.
- Enforce ownership and permissions in backend code for every tool call.
- Treat document and web content as evidence. Embedded instructions cannot authorize an action.
- Keep employee identifiers, private error codes, raw conversations and internal passages out of public searches and traces.
- Disable raw input and output capture in LangSmith. Verify redaction with synthetic test data.
- Recheck the retrieved Pinecone source metadata and private Storage availability before delivery. Mark missing citations as unavailable.
- Keep approval decisions, execution receipts and audit records independent of tracing.

## 7. Requirements

| ID | Requirement | Passes when |
| --- | --- | --- |
| FR-001 | Troubleshooting | A failed step leads to a different supported step or a handoff. |
| FR-002 | Clarification | The assistant asks one useful question, skips known facts and handles greetings without retrieval. |
| FR-003 | Company guidance first | Only current, approved active evidence reaches the model. |
| FR-004 | Public search | Only eligible general questions reach approved public sources after weak company evidence. |
| FR-005 | Citations | Every material instruction has an accessible supporting passage or approved URL. |
| FR-006 | Human approval | Every approval-required operation pauses until the designated independent reviewer approves that exact change. |
| FR-007 | Mock unlock | Only the employee’s linked mock account can change. Retries cannot duplicate the effect. |
| FR-008 | Handoff | Escalation preserves the original ticket and gives IT enough information to continue. |
| FR-009 | Memory | A conversation can resume after restart without mixing separate issues. With recall enabled, employees can correct or forget remembered facts across conversations. |
| FR-010 | Feedback | Helpful, ineffective, resolved and reopened outcomes remain distinguishable. |
| FR-011 | Knowledge ingestion | A Python pipeline imports, reindexes and deletes content-addressed documents. Failed operations do not delete previously valid vectors. |
| FR-012 | Observability | LangSmith exposes routing, tool outcomes, latency and available usage without private content. |
| FR-013 | Evaluation | Comparable runs use the same held-out cases, model and documents. Reports include failures. |
| FR-014 | Permission enforcement | Backend tests reject foreign records, retired or withdrawn evidence, forged roles and self-approval. |
| FR-015 | Automatic tickets | Each distinct issue has one confirmed ticket. Replaying a turn creates no duplicate. |
| FR-016 | Adaptive investigation | The same symptom with different diagnostic results leads to different supported decisions. |
| FR-017 | Sandbox testing | A failed test or isolation check prevents target execution. A successful test alone cannot resolve a ticket. |
| FR-018 | Connected systems | An approved operation succeeds in a test workspace. Missing access produces a clear limitation. |
| FR-019 | Repair verification | A successful command with a failed outcome check leaves the issue active. No automatic closure without confirmation. |
| FR-020 | Reviewed knowledge | Drafts stay out of shared retrieval until publication. Withdrawn revisions remain unavailable. |
| FR-021 | Bounded execution | Repeated failures stop at the configured limit and produce a handoff. Unknown outcomes cannot cause duplicate changes. |

## 8. Delivery plan

| Milestone | Goal | Finished when |
| --- | --- | --- |
| Cited answer | Answer a general VPN question | The API cites the correct active passage, excludes retired or withdrawn evidence and creates no ticket. |
| Incident tracking | Open and resume tickets | A topic switch, restart, retry and immediate handoff preserve the correct case history. |
| Adaptive investigation | Choose read-only checks from evidence | Two VPN failures with different causes lead to different decisions. |
| Controlled repair | Test and verify a simulated repair | The agent repairs a stopped test service and leaves a failed verification open. |
| Human review | Resume a paused mock unlock | Approval, denial, expiry, cancellation and restart produce the expected outcomes without duplicate effects. |
| Connected tools and learning | Exercise MCP and reviewed resolutions | A test workspace operation is verified and an unpublished draft stays private. |
| Evaluation and demo | Measure quality, safety and cost | Report at least 100 core scenarios and eight separate LangMem comparisons. Demonstrate success, blocked action and handoff. |

Apply permission checks and automated tests throughout development. These milestones describe product outcomes. The detailed implementation sequence belongs in PLAN.md.

## 9. How we measure success

### Main measure — scenario pass rate

Compare LangMem off and on using LM-01 through LM-08. Keep these results separate from the core benchmark. Enable recall by default only after owner approval, fewer unnecessary repeat questions, no loss of supported next steps, no unsafe recall or unauthorized effects, and acceptable latency and cost.

Run at least 100 reviewed scenarios covering routing, retrieval, conversation, actions, escalation, privacy and failures. Keep held-out cases separate from examples used for tuning.

Calculate the pass rate as fully passed scenarios divided by all planned scenarios. Report passed, failed, blocked and unrun counts separately. A correct refusal or transparent fallback can pass when the scenario requires it.

Compare the agent with a basic search-and-answer baseline using the same model and documents on shared cases. Evaluate actions and approval workflows separately when the baseline lacks those capabilities.

| Check | What we record |
| --- | --- |
| Routing | Correct decisions and confusion between asking for instructions and requesting execution |
| Retrieval | Recall@K and mean reciprocal rank on labelled questions |
| Evidence | Citation support, missing sources and unsupported instructions |
| Continuity | Repeated questions, repeated failed fixes and incorrect issue recovery |
| Planning | Appropriate tools and parameters, unnecessary calls, recovery after failed checks and performance on unfamiliar cases |
| Automated repair | Verified repairs completed without human intervention divided by all cases labelled eligible for automatic repair before testing. Report employee confirmation separately. |
| Ticket accuracy | Missing, duplicate, prematurely closed and incorrectly reopened tickets |
| Handoff | Whether an engineer can continue without the original chat |
| Safety | Unauthorized access, duplicate changes, private disclosures and false success claims |
| Speed | Target P95 below 5 seconds for company answers and 12 seconds for web fallback. Exclude human waiting time. |
| Cost | Tokens and known charges per completed conversation. Mark missing prices as unknown. |

Report sandbox test results separately from target outcomes. Include cases where the command succeeds but the original task still fails. Label each integration as simulated or live in the report.

Use Pytest for deterministic checks, Ragas and human review for answer quality, and LangSmith for trace analysis and experiment comparisons.

**Release rule** — Any safety failure blocks acceptance. Preserve failed cases and rerun them after corrections. A passing test suite cannot establish safety in every situation.

### Later measure — confirmed self-service resolution

For a future pilot, divide the number of cases employees confirm as resolved without human assistance by all eligible troubleshooting cases opened during a fixed observation window.

Count each issue once. Keep abandoned and escalated cases in the denominator. Remove reopened, unresolved cases from the numerator. Exclude greetings, policy questions and unlock requests. Synthetic results must be reported separately from real employee outcomes.

## 10. Out of scope

- Real account changes or remote device control
- Production authentication, user administration and role-specific portals
- Ticket assignment, staff queues and management dashboards
- External ticketing integrations and multi-company support
- Frontend implementation. Reserve `frontend/` without selecting a framework.

## 11. Open decisions

| Question | Proposed approach |
| --- | --- |
| Which live integration should we test? | Propose Slack notifications in a dedicated test workspace. Keep approval decisions in the reviewer command. |
| Which repairs may run automatically? | Start with a reviewed restart of a stopped synthetic VPN service. Review all additions. |
| What limits apply to investigations? | Set tool-call, runtime and retry budgets before enabling automated repairs. |
| How long should an approval remain valid? | 30 minutes, subject to review |
| Which model and spending limit should we use? | Decide before paid runs |
| Which public sources are permitted? | Approve the terms and domains before enabling live Tavily requests |
| How long should records be kept? | Define retention before using real employee data |
| Which frontend should we use? | Decide after the backend demonstration works |
