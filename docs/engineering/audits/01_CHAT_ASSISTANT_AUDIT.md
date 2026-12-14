# Report 1: Chat Assistant audit (`RayneOps/chat`)

Date: 2026-12-13. Read-only audit. Paths are relative to `RayneOps/chat/` unless stated.

## Verdict

A clean, small, tested **sandbox**. It drafts AI replies to simulated messages and holds them for approval. It cannot receive or send a real WhatsApp message or email, and two defects affect the approval and handoff flow. It is not ready for customers.

## What was executed

Run on a copy of the tracked files; no `.env` or database files were copied.

| Check | Result |
|---|---|
| `pytest` (SQLite) | 41 passed |
| `pytest` (PostgreSQL 15) | 41 passed |
| `alembic upgrade head`, `check`, `downgrade base`, `upgrade head` | Passed, no model drift |
| `tsc --noEmit` (web) | Passed |
| Behaviour probes (handoff, login limit, input validation) | Defects below |

Not run: live NVIDIA calls, Playwright E2E, `next build`, Docker build. The web app was checked by type-check and search, not read line by line.

## Architecture

```mermaid
flowchart LR
  Web[Next.js web :3001] -->|JWT bearer| API[FastAPI :8001]
  Sim[Inbox simulator] --> API
  API --> PG[(PostgreSQL 15)]
  API -->|mock or HTTPS| NV[NVIDIA chat completions]
  API --> OUT[outbound.py: block or log only]
  W[Celery worker: no tasks] --- R[(Redis)]
  WA[WhatsApp / email]:::missing -.not implemented.-> API
  classDef missing stroke-dasharray: 5 5
```

- **Code:** `apps/api/{main,models,schemas,auth,deps}.py`, `routers/`, `services/`, `migrations/versions/0001`, `0002`.
- **Tables:** users, organizations, organization_members, business_profiles, knowledge_documents, conversations, messages, follow_up_jobs, subscriptions.
- **Git:** tracked in the `RayneOps` repository (one commit, `2043c34`), no uncommitted changes in `chat/`.

## Feature status

| Capability | Status | Evidence / limit |
|---|---|---|
| Business accounts and workspaces | Working and tested | `routers/workspace_router.py` |
| Multi-user access | Partially implemented | Roles enforced (`deps.py`); no invite or team endpoints |
| User-defined permissions | Not implemented | Four fixed roles; one workspace setting (`autonomy_level`) |
| Company knowledge | Partially implemented | Create and list only. No edit or delete |
| Document ingestion | Not implemented | Pasted text only; no PDF, DOCX or URL import |
| Retrieval / RAG | Not implemented | All documents are concatenated into every prompt (`nvidia_service.py`, `generate_response`); no chunking, search or size limit |
| AI response generation | Implemented but unverified (live); tested with mock and a stubbed NVIDIA transport | `services/nvidia_service.py` |
| Conversation classification | Implemented but unverified (live) | Five labels; unknown output requires approval |
| Conversation memory | Not implemented | Only the latest message is sent to the model |
| Message history | Working and tested | No pagination |
| Approval workflow | Partially implemented | Approve, edit, reject work on messages; conversation status is wrong (defect 1) |
| Human handoff | Partially implemented | A status label only (defect 2) |
| Follow-ups | Partially implemented | Stored; nothing executes them (`followup_router.py`) |
| WhatsApp | Not implemented | No adapter, webhook or credentials |
| Email | Not implemented | No adapter, inbound or outbound |
| Outbound delivery | Mocked or simulated | `services/outbound.py`; `live` is refused at startup |
| Conversation analytics | Partially implemented | Counts on the dashboard; no analytics API |
| Billing | Mocked or simulated | No payments; reply quota enforced on the inbox only |
| Audit log | Not implemented | Only `decided_by_id` / `decided_at` on messages |

## One conversation, traced

1. `POST /api/inbox/{org}/messages` (a team member types a "customer" message).
2. Role check `require_agent`, then monthly reply quota.
3. Conversation is found or created by customer identifier and channel. The message is committed.
4. Profile and **all** knowledge documents are loaded.
5. One model call classifies the message; a second drafts the reply.
6. `approval_policy.requires_approval`: complaints, pricing, human requests and unclassifiable messages always wait; others wait unless autonomy is `auto`.
7. Waiting drafts are queued. Others go to `outbound.dispatch`, which blocks or logs.
8. A person approves (optionally editing) or rejects. Nothing is ever delivered.
9. If the model fails, no reply is stored and the conversation is marked for a human.

## Confirmed defects

| # | Severity | Defect |
|---|---|---|
| 1 | High | **Conversation status never updates after approve, reject or auto-send.** It stays `AWAITING_APPROVAL` with nothing pending, and a reject never hands off to a human. Cause: `autoflush=False` (`database.py`) and no flush before the pending count in `_refresh_conversation_status` (`routers/inbox_router.py`). Reproduced; adding `db.flush()` fixed approve and reject on a scratch copy. Tests do not check status after these actions |
| 2 | High | **Handoff is not sticky.** The inbound handler ignores `HUMAN_HANDLING`, drafts a new AI reply and overwrites the status. With autonomy `auto`, the AI would answer a customer a person had taken over. There is also no endpoint for a human to send a reply, take over or resolve |
| 3 | Medium | No login rate limit (20 bad attempts all answered) |
| 4 | Low | `"ai_tone": null` on profile update returns 500 |

## Security and reliability

Working: Argon2 passwords, tenant checks on every workspace route (tested across 16 cross-tenant requests), explicit CORS, production refuses insecure defaults, no silent fallback to mock.

Gaps (from code unless marked above):

- JWT in `localStorage`, 24 h, no revocation, refresh or logout. Registration marks users verified without verifying.
- `/health/ai?verify=true` is unauthenticated and makes a keyed call to NVIDIA.
- `/train` and `/test-response` spend model calls without counting against the quota.
- Outbound log lines include the customer's phone or email (`services/outbound.py`).
- No delete or retention path for conversations or knowledge.
- Auto mode relies on a model classifying untrusted text; a crafted message could be labelled routine and skip approval.
- No webhook verification, idempotency, retries or background jobs, because there is no channel yet.
- `docs/security/security-baseline.md` opens with controls that do not exist; its "Actual state" section is the accurate part.

## To reach a real WhatsApp pilot (estimate: 8 to 12 engineer-weeks)

1. Fix defects 1 and 2; add takeover, human reply and resolve.
2. Meta WhatsApp Cloud API: webhook signature verification, idempotent ingestion, send adapter, templates and the 24-hour window, delivery receipts, opt-out.
3. Move drafting and sending to Celery with retries.
4. Conversation history in prompts; knowledge chunking and retrieval.
5. Encrypted channel credentials, rate limits, audit log, retention and deletion, team invites.

Meta business verification and template approval are external lead times that are not in the estimate.
