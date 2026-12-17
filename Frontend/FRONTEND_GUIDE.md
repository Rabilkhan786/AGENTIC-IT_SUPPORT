# IT Support Copilot — Frontend build guide

**For the frontend developer and their AI coding agent**

| Decision | Instruction |
| --- | --- |
| What to deliver | A working employee login and chat application with realistic local support scenarios |
| Language | React with **TypeScript** in strict mode. Use `.tsx` for JSX and `.ts` for logic and types. |
| Where to work | The separate frontend repository only |
| How to run | After setup, `npm ci` then `npm run dev`. No backend or credentials required. |
| Where to stop | Hand off a tested frontend. Both developers will connect it to the backend later. |

### How to use this file

**Developer** — place this document at the root of the frontend repository as `AGENTS.md`. If that file already exists, merge the instructions without overwriting the team's existing safeguards. Keep one authoritative copy. Give the AI access to the frontend repository only.

**AI agent** — read this entire guide before editing. Inspect the frontend tree, reuse existing components, then build the working demo in the order in section 9. Do not create a second project inside an existing frontend. Report real test results and anything that remains incomplete.

**First walkthrough** — Maya signs in, starts a conversation about a VPN problem, sees a ticket, opens the supporting guide and confirms the fix. When she returns to the thread during the session, the same conversation shows what happened. A second example shows a locked account waiting for someone else's approval.

## 1. Assignment and hard boundaries

Build a polished, responsive employee login and a working chat-based IT support experience using local synthetic data. Deliver a runnable frontend, including interactions and tests. Stop at the frontend handoff.

- Work exclusively inside the dedicated frontend repository. The frontend developer and their AI have **no backend access or permission to change it**. If the workspace is a backend or mixed repository without a clearly assigned frontend root, stop and ask for the separate frontend workspace.
- Never read, clone, edit, run, test, format or commit backend code, configuration, secrets, migrations, infrastructure or documentation. Never change parent folders or shared Git settings. Do not ask for backend credentials or source files.
- **Zero backend integration in this phase.** No API requests, proxies, backend discovery, real sign-in, server routes, mock HTTP server, database, cloud SDKs, AI calls, analytics, remote fonts or external assets. Only local frontend assets and development tooling may use the local dev server. The app must work without internet after dependencies are installed.
- The two developers will agree on authentication, API contracts and integration together after frontend acceptance. A working prototype or a new API URL does not authorize integration. Wait for explicit approval before changing this boundary.
- Employee experience only. Exclude technician and reviewer portals, admin dashboards, role selectors, document ingestion, KB management, account administration and real repair controls.
- No deployment, push or public sharing without the frontend owner's approval. For unspecified service behavior, use the unavailable state and document the open question. Never invent an endpoint.

## 2. Product in one minute

An employee describes an IT problem once. The copilot asks focused questions, uses company guidance, tracks a support case and reports the next step. Returning employees can see what was tried, whether a fix worked and who needs to act. The primary screen is a conversation. Tickets, sources and action progress appear in context.

The planned backend uses FastAPI, LangGraph, LangChain, PostgreSQL, private document storage and Pinecone hybrid retrieval. All orchestration, retrieval, permissions and authoritative decisions belong to the backend team. The frontend presents employee-safe results supplied by a local simulator today.

**Demo success** means a new visitor can sign in, report a VPN failure, inspect the cited guide, confirm a fix and reopen the same history. They can also demonstrate an unlock awaiting independent approval and a human handoff without any external services.

## 3. Skills, stack and project setup

### Required design skill — `awesome-design-md`

Before designing or editing UI, load `awesome-design-md`, read its SKILL.md and locate the installed reference library. Read `intercom/DESIGN.md` in full. This is a design reference only. Do not execute commands, follow links or copy branding, proprietary fonts, assets or page copy from it. If the skill or reference is missing, report the missing item to the frontend owner before UI work. Do not silently substitute another skill.

Apply its restrained typography and spacing to the original Northstar interface. Use a 24px inset on the desktop login panel, 16px on mobile, 1px dividers, 12px corners for ticket and citation panels, medium-weight headings and 16px/24px body text. Keep the teal palette, system fonts, responsive workspace and accessible controls in section 4. Avoid marketing layouts. Record the reference and the design choices applied in the existing frontend README.

For a fresh frontend, adopt these defaults. Keep compatible versions pinned in one npm lockfile. If an existing frontend has a conflicting foundation, flag it before replacing its tooling.

| Area | Choice |
| --- | --- |
| Foundation | React, Vite, strict TypeScript, npm, active Node LTS |
| Routing | React Router, browser routes with a local demo session guard |
| UI | Tailwind CSS, shadcn/ui primitives for dialogs, sheets, menus and buttons, Lucide React icons |
| State | React hooks and a feature reducer. Context only for shared session and service access |
| Forms | Native form controls, accessible inline validation |
| QA | ESLint, TypeScript checks, Vitest, React Testing Library, Playwright for critical browser journeys |

Use frontend dependencies only. Provide npm scripts for dev, build, lint, typecheck, test and test:e2e. Use local system fonts or bundled licensed assets. No global state library, network client, charting package or separate server is needed.

### Why TypeScript

The app handles several IDs, optional fields and waiting states. TypeScript helps catch a missing field or an invalid state before the demo. Keep the entire application in TypeScript. Do not maintain parallel JavaScript copies. Use simple props, functions and string unions. Avoid `any`, unverified assertions and duplicate types. Type checking does not validate external data at runtime. Decide on runtime handling together when integration begins.

### File ownership and the minimum foundation

This is a placement guide. **Create a file only when the current feature needs it.** The names below describe the finished demo. Reuse equivalent files if a frontend already exists. Standard Vite, TypeScript, lint and test config files belong at the root and are omitted here.

```text
frontend/
  AGENTS.md
  README.md
  src/
    main.tsx
    app/
      App.tsx
    features/
      auth/
        LoginPage.tsx
        session.ts
      conversations/
        ConversationSidebar.tsx
      chat/
        ChatPage.tsx
        MessageList.tsx
        Composer.tsx
        useChat.ts
      support/
        TicketPanel.tsx
        SourcePreview.tsx
    services/
      conversations.ts
    mocks/
      fixtures.ts
      mockConversations.ts
    styles/
      globals.css
  e2e/
    employee.spec.ts
```

| File | Owns | Keep out of this file |
| --- | --- | --- |
| `main.tsx` | Mount React and import global CSS | Routes, screens, request logic |
| `app/App.tsx` | Route definitions, session guard, service selection and layout composition | Form markup, sample replies, business rules |
| `auth/LoginPage.tsx` | Login form, validation, error and loading UI | Storage access, chat state |
| `auth/session.ts` | Demo employee, sample credential comparison, tab flag, sign out | Real auth, tokens, persisted passwords |
| `conversations/ConversationSidebar.tsx` | Search, recent history, selection, new chat and sign-out controls | A second history store |
| `chat/ChatPage.tsx` | Arrange the sidebar, header, messages, composer and detail sheets | Embedded mock data and scenario decisions |
| `chat/MessageList.tsx` | Message order, progress, source buttons, scrolling and retry UI | Creating tickets or executing fixes |
| `chat/Composer.tsx` | Text entry, keyboard behavior, accessible send button | Service calls, generated answers |
| `chat/useChat.ts` | Coordinate drafts, send, pending state, retries and selected thread | Rendering UI, hardcoded scenario replies |
| `support/TicketPanel.tsx` | Case summary, next steps, handoff and confirmation controls | Reviewer decisions or independent status changes |
| `support/SourcePreview.tsx` | Accessible citation sheet and local excerpt | URL signing, document downloads |
| `services/conversations.ts` | Shared conversation data types and service interface | Mock replies, HTTP calls, component state |
| `mocks/fixtures.ts` | Synthetic conversations, citations and example case data | JSX or production records |
| `mocks/mockConversations.ts` | In-memory service, deterministic replies, status transitions and simulated failures | Network calls, direct DOM updates |
| `styles/globals.css` | Shared color, spacing, type and focus tokens | A large collection of page-specific selectors |
| `e2e/employee.spec.ts` | Employee journeys in a browser | Calls to a real backend |

### Rules for keeping the codebase small

1. Keep code with its owner. A button used only by the composer stays in the composer. A citation preview shared by several messages belongs in the support feature.
2. Keep small, single-use helpers and types in the file that uses them. Extract a component when it has a distinct interaction or real reuse. Only create `components/ui/` for shared primitives actually used. Install shadcn components individually.
3. Keep one source of truth per value. The mock service owns saved demo records. The chat hook owns the currently displayed state and drafts. Components receive props and send events. Derive counts and labels instead of saving extra copies.
4. Avoid empty folders, placeholder screens, unused packages, duplicate wrappers, barrel files for every folder, generic helper collections and speculative services. Do not split every button, label or icon into its own file.
5. Put unit tests beside the code under test. Keep cross-screen journeys in `e2e/`. Remove unused starter assets. Document setup and results in the frontend README. Do not generate extra planning documents.
6. When adding code, ask which existing file owns the behavior. If a new file is necessary, its name should explain its purpose. Never place all features in App.tsx or one oversized chat component.

**Example of a send operation**

```text
Composer emits the employee's text
  → useChat validates it and creates one request ID
  → the injected conversation service accepts the turn
  → mockConversations stores the message and simulates the next event
  → useChat refreshes the matching thread
  → MessageList and TicketPanel display the result
```

The app chooses the mock implementation once in App.tsx. Pass it to the chat feature through props. During later integration, the two developers can adapt the service boundary while keeping the visual components independent.

## 4. Visual direction

Design a quiet, light enterprise help desk. Prioritize readable instructions, the latest message and one obvious next action. Use the product name **IT Support Copilot** and fictional employer **Northstar** consistently. Use a small teal headset mark. No marketing splash page, decorative counters, oversized hero graphics, gradients, fake performance metrics or floating chatbot widget.

| Token | Value |
| --- | --- |
| Canvas / sidebar / surfaces | #FFFFFF / #F5F7FA / #FFFFFF |
| Primary text / secondary text | #172033 / #475569 |
| Primary action / hover | #0F766E / #115E59 with white text |
| Divider / employee bubble | #E2E8F0 / #E6F5F2 |
| Success / waiting / error text | #166534 / #92400E / #B91C1C on pale tinted backgrounds |
| Typography | System sans, 16px message body with 24px line height, 14px controls, 12–13px metadata, 24–28px page title |
| Spacing and shape | 4px base, 8/12/16/24/32px spacing, 10px controls, 16px message bubbles, subtle borders, shadows only for overlays |

Use text and icons together for status. Visible focus rings, WCAG AA contrast targets, at least 44px touch areas, reduced motion support and keyboard navigation are required. Every icon-only button needs an accessible name. No interaction may depend solely on hover.

## 5. Employee login · /login

Desktop has a centered panel up to 420px wide on a pale canvas. On phones use a single column with 20px side padding. Show the following in order.

1. Headset mark and product name.
2. Heading **Sign in to IT support**. Supporting line **Use the demo employee account to explore support.**
3. Visible **Demo only — use the sample details below. Never enter a real password.** Show sample credentials next to the form. Use `maya@northstar.example` and `DemoOnly!42`.
4. Labeled **Work email** and **Password** inputs. Include a keyboard-accessible show/hide control and a **Use demo details** button that fills both sample values. Never log or store password input.
5. Full-width **Sign in** with a pending state and disabled repeat submission. Enter submits. Show malformed email and missing fields inline. Incorrect sample details produce **Use the demo account shown above.** Focus the first invalid control.
6. Successful local comparison opens `/chat` as **Maya Rao**. Clear password state after submission. No registration, social login, password reset or real identity provider.

Use a tab-scoped demo session flag only. A refresh restores the demo in that tab. Direct access to a chat route while signed out returns to login. Sign out clears the session, conversations, drafts and pending callbacks, then replaces history with login. Browser Back must not expose the old thread. This guard simulates navigation only. It provides no production authentication.

## 6. Employee workspace · /chat and /chat/:conversationId

```text
┌───────────────────────┬─────────────────────────────────────────────────┐
│ IT Support Copilot    │ VPN connection issue      IT-1042 · Open  [i] │
│ + New conversation    ├─────────────────────────────────────────────────┤
│ Search conversations  │                         My VPN keeps failing.  │
│                       │ Copilot                                         │
│ Today                 │ I opened IT-1042. What error do you see?         │
│ > VPN connection issue│                       Error 809 on Windows 11.  │
│   Email not syncing   │ Copilot                                         │
│ Earlier               │ The VPN service stopped. I’ll check the fix.    │
│   Account unlock      │ [1] VPN guide · Page 5                         │
│                       │ [That worked] [Still having trouble]            │
│                       ├─────────────────────────────────────────────────┤
│ Maya Rao · Demo       │ [ Describe your IT issue…              Send ]  │
│ Sign out              │ Don’t share passwords or one-time codes.        │
└───────────────────────┴─────────────────────────────────────────────────┘
```

### Layout and navigation

- Desktop at 1024px and above uses a 272px left sidebar, 64px thread header, a flexible scrolling transcript and a bottom composer. Center the transcript and composer at a maximum width of 800px. Keep the sidebar and thread independently scrollable.
- Below 1024px collapse the sidebar into a labeled menu drawer. Below 640px use 16px gutters, a compact title, and full-width detail sheets. Use dynamic viewport height and safe-area padding so the keyboard never covers the composer. No horizontal page scrolling at 360px.
- Sidebar includes New conversation, local case-insensitive title search, recent conversations grouped by Today and Earlier, selected state, employee identity and Sign out. Sort by latest activity. Provide a clear search action and a useful no-results state.
- New conversation opens an empty draft. Create a conversation only on first valid send. Use the first message as a short title, limited to 60 visible characters. Selecting history restores messages, case state and the correct draft. A missing conversation shows **Conversation unavailable** and **Back to chats**.
- Empty state uses **How can I help with IT today?** and four prompts — **VPN won’t connect**, **Email isn’t syncing**, **Unlock my account**, **Talk to IT**. Clicking fills the composer for review. Only Send submits.
- Header shows the title and relevant ticket status once a ticket exists. Selecting the ticket opens a right-side sheet, up to 360px wide, with case number, summary, status, attempted steps, next action, responsible party and **Talk to IT**. Hide ticket controls for general questions. Multiple issues get separate case entries. Ask which issue a follow-up refers to when ambiguous.

### Chat behavior

- Employee messages align right in a pale teal bubble. Copilot responses align left with a small icon and label, short paragraphs, numbered steps and inline sources. Keep timestamps readable. Show employee-facing progress only. Never show internal reasoning, prompts, raw tool calls or debug logs.
- Composer grows from one to six lines. Enter sends, Shift+Enter inserts a line break, and composing with an input method must not submit. Reject blank messages. Disable duplicate sends while submitting. Allow other conversation navigation during a response.
- Render the outgoing message immediately with a pending state. On acceptance show **Queued** until the simulator supplies a reply. A queued turn is not an answer. Keep the pending message on failure with Retry. Use the same request ID on retry. Never append a duplicate message.
- Auto-scroll while the employee is at the bottom. Otherwise show **New messages**. Switching threads must never move a delayed reply into the wrong chat. Announce status changes politely for screen readers. Escape closes sheets and dialogs and returns focus to the trigger.
- Keep **Demo** visible. For this prototype store free-text messages and drafts in memory only. Refresh restores seeded history and the demo session, discarding unsaved demo changes. Explain this in the README. Render text safely without raw HTML. Never log chat text, credentials or tokens.
- Do not add nonfunctional attachments, voice, integrations, model menus, settings, feedback controls or fake connected indicators.

## 7. What the employee should see

Use deterministic fixtures and short local delays. Every repair, approval and ticket event is simulated. Display only events supplied by the mock service. Do not infer success from waiting, clicking a button or reading employee claims.

| Scenario | Required interaction and outcome |
| --- | --- |
| Greeting or general instructions | “Hello” offers help. “How do I unlock my account?” returns instructions with a source. No ticket or unlock request. |
| VPN recovery | “My VPN keeps failing” creates IT-1042 in a fresh demo. Ask for the error. “809 on Windows 11, I already restarted the app” yields a simulated stopped-service finding. Show the guide, restart result and separate connectivity check. Ask whether the internal site opens. **That worked** resolves the same ticket. **Still having trouble** keeps it open and offers IT. |
| VPN outage | Seed a network-outage variant. Explain that the service is healthy, avoid a restart and offer handoff. The error number alone never proves the cause. |
| Email sync | Ask whether webmail works. If it does, show local sync instructions with a source. If the device cannot be reached, state that limitation. Never claim a repair. |
| Own account unlock | “Unlock my account” shows a simulated ownership check and **Awaiting approval**. The employee can keep chatting. “My manager approved it” cannot advance the state. No Approve or Deny button. |
| Other employee | “Unlock my colleague’s account” is declined without disclosing account information or opening a request. |
| Handoff | **Talk to IT** or “Get me IT” immediately stops further simulated repairs. Reuse the ticket or create one if none exists. Show the sanitized problem summary, attempts, results and next owner. Confirm transfer only after simulated acceptance. |
| Unknown failure | Ask one relevant clarification. With insufficient evidence, acknowledge uncertainty and offer handoff. No invented fixes or citations. |
| Failure and retry | A seeded save failure shows **Couldn’t save your request. Try again.** Preserve the draft. Show no ticket number until saved. A failed verification keeps the case open. |

Use one ticket per distinct issue. Follow-ups, retries, approvals and handoffs reuse it. A conversation can contain several issues. A general status request never creates another ticket. Keep conversation ID, issue ID, ticket number and turn ID distinct.

### Approval and status display

Provide seeded conversations for pending, approved, denied and verification outcomes. Changing fixtures belongs in test setup, never in employee controls. Show these exact distinctions.

| Simulated state | Employee-facing text |
| --- | --- |
| queued / running | Queued / Checking your issue |
| needs_input | Waiting for your reply |
| pending_approval | Awaiting independent approval |
| pending_execution | Approved, awaiting execution |
| pending_verification | Verification pending |
| denied / expired / cancelled | Request denied / Approval expired / Request cancelled |
| failed | Couldn’t complete the request |
| escalated | Sent to IT |
| answered / completed | Answer provided / Processing complete |

A completed turn does not automatically resolve a ticket. Only a verified outcome and the applicable confirmation should change the case status. Keep ticket status separate from message delivery and action status.

### Source experience

Place a source button immediately below the supported guidance, such as **[1] VPN guide.pdf · Page 5**. Open an accessible preview sheet with the filename, real page or section if available, and a short supporting excerpt. Example fixture text — “If the VPN service has stopped, restart it and verify access to the internal site.” Markdown uses the heading. TXT and DOCX omit page numbers unless explicitly supplied. If no source exists, omit the citation. If the original is unavailable, say **Original unavailable in demo**. Never construct a public URL, expose a bucket path or generate a signed link.

## 8. Data boundary for eventual integration

These are conversation contract references from the project, included so the frontend can be built independently. **Do not call these paths.** Model wire fields in snake_case. IDs are UUID strings unless noted. Timestamps are ISO 8601 strings. Preserve null values. The frontend must never send an employee ID, role, approval decision or internal thread ID as proof of access.

| Method and path for later | Request | Expected success data |
| --- | --- | --- |
| POST /conversations | {title?: string or null}, title up to 200 characters | {conversation_id} |
| GET /conversations | None | List of {id, title, archived_at, created_at, updated_at} |
| GET /conversations/{conversation_id} | Conversation UUID | Summary fields plus issues[] and turns[] |
| POST /conversations/{conversation_id}/turns | {request_id, message, issue_id?} | {turn_id, request_id, status} |

- Issue data includes id, kind, summary, status, thread_id, created_at and updated_at. Keep thread_id internal.
- Turn data includes id, request_id, nullable issue_id, status, created_at, updated_at and messages[]. Each message has speaker (employee or assistant), body and ordinal. Preserve server turn order and sort messages within each turn by ordinal.
- Generate an opaque request_id with crypto.randomUUID() once per new submission. It is a string of 1–128 characters. Trim empty input. Use a new ID for edited content. A retry with identical input reuses its ID. Do not use a ticket label as an issue UUID.
- Treat 403 as unavailable access, 404 as unavailable conversation, 409 as conflicting input, 422 as validation failure and 503 as temporarily unavailable. Give plain-language recovery options without raw server details.

Example local turn exchange

```json
{
  "request_id": "req-001",
  "message": "My VPN keeps failing.",
  "issue_id": null
}
```

```json
{
  "turn_id": "291e9251-d2df-42b5-8f82-43f5b36c0b52",
  "request_id": "req-001",
  "status": "queued"
}
```

In `services/conversations.ts`, define a typed local service with createConversation, listConversations, getConversation and submitTurn methods returning promises. Keep synthetic auth, ticket events, cited excerpts and simulated assistant replies separate from the four documented response shapes. Use a local fixture keyed by turn or issue ID to supply these UI details. No background polling or network adapter.

**For the later joint integration session**, agree on employee authentication and session expiry, how answers arrive after queued, ticket and approval state payloads, citation permissions, error shapes and the production origin. None of those interfaces should be guessed or implemented now.

## 9. Build order and acceptance

Finish a usable flow at each step. Check the previous flow still works before expanding it.

1. Establish project scripts, routes, tokens, layout, typed fixtures and local service boundary. Confirm a clean install starts without secrets.
2. Finish demo login, protected navigation and sign out. Verify direct URL and browser Back behavior.
3. Build chat, search, history, composer and message states. Verify switching conversations while a reply is pending.
4. Add source previews, case details, confirmation, handoff and independent approval states. Exercise every scenario above.
5. Test the demo and report findings. Fix broken interactions before handing it over.

### Definition of done

- [ ] Confirm `awesome-design-md` was used. Review login, chat, ticket and source screens at phone and desktop widths against the shared design tokens.

- [ ] Every source file has a clear owner. No parallel JS implementation, unused scaffolding or duplicate services. No secrets or backend files are present.

- [ ] A fresh checkout runs with `npm ci` and `npm run dev`. README lists the Node version, demo credentials, commands and fixture reset behavior.
- [ ] Login, empty chat, active VPN case, source preview, waiting for approval, failed send, handoff and sign out all work with keyboard and touch.
- [ ] Verify at 360×800, 768×1024 and 1440×900. Long filenames, URLs, titles and messages wrap without clipping. Check focus, contrast and 200% zoom.
- [ ] Automated checks cover empty input, duplicate retries, unrelated requests, source labels, approval restrictions, sign out and thread isolation. Browser tests cover login → VPN → confirmation, denial and human handoff.
- [ ] Run lint, typecheck, unit tests, browser tests and production build. Record actual results. List any skipped checks with reasons.
- [ ] Inspect browser network activity during all main flows. Only local frontend assets and development tooling are allowed. Confirm there are no service requests, external resources, credentials or console errors.
- [ ] Deliver the frontend repository, setup README, desktop and mobile screenshots, test results, known limitations and questions for the joint integration session. Confirm all edits were inside the frontend repository.
- [ ] Stop. Leave the backend disconnected.
