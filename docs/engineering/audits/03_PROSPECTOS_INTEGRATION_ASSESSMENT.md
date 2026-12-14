# Report 3: ProspectOS integration assessment

Date: 2026-12-13. Companion to reports 1 (Chat) and 2 (Social) and to `../AUDIT_2026-12-13.md` (ProspectOS). Read-only.

## Recommendation

- **Keep all three separate. Merge nothing for V1.**
- **Chat:** stays an independent product. In V2, connect it to ProspectOS through a small authenticated API, only after it has a real channel.
- **Social:** stays a separate product. Revisit a light connection (shared business context) after V2.
- **Share contracts, not code:** one sign-in and one AI gateway are worth building later. Both are prerequisites for integration, not V1 work.
- **V1 effort belongs in ProspectOS:** its own blockers (uncommitted code, broken migrations command, qualification and outreach not built) outrank any integration.

## Today

```mermaid
flowchart TB
  subgraph P[ProspectOS]
    PW[web] --> PA[API] --> PD[(PG 16)]
  end
  subgraph C[Chat]
    CW[web] --> CA[API] --> CD[(PG 15)]
  end
  subgraph S[Social]
    SW[web] --> SA[API] --> SD[(PG / SQLite)]
  end
  PA --> NV[NVIDIA]
  CA --> NV
  SA --> NV
  G[RayneOps AI Gateway: no callers]
```

## Proposed V2

```mermaid
flowchart LR
  ID[Shared sign-in] --> PA[ProspectOS API]
  ID --> CA[Chat API]
  PA -->|approved handoff: contact, consent, context| CA
  CA -->|signed events: reply, handoff, opt-out| PA
  PA --> G[AI Gateway]
  CA --> G
  SA[Social API] -.later.-> G
  G --> NV[NVIDIA]
```

Each product keeps its own database. No product reads another's tables.

## AI providers

| | ProspectOS | Chat | Social |
|---|---|---|---|
| Interface | `apps/api/app/ai/provider.py` | `services/ai_provider.py`, `nvidia_service.py` | `services/ai_service.py` |
| Style | Async | Async | Sync |
| Model setting | `NVIDIA_CHAT_MODEL` plus per-task overrides | `NVIDIA_MODEL` | `NVIDIA_MODEL` |
| Model | Default `meta/llama-3.3-70b-instruct` (no local `.env`) | Local `.env`: `nvidia/nemotron-3.5-bolt-e4b` | Local `.env`: `nvidia/nemotron-3-ultra-550b-a55b` |
| Embeddings / rerank | Configured, never called | None | None |
| RAG | None | None (concatenates documents) | None |
| Structured output | JSON extraction (`app/ai/structured.py`) | Label parsing | Plain text |
| Streaming / tools / memory | None | None | None |
| Usage records | `usage_events` | None | None |

None of the three calls the AI Gateway. Live model behaviour was not tested in Chat or Social.

**AI Gateway** (`RayneOps/RayneOps AI Gateway`, its own repository, commit `83de7d0`): TypeScript/Fastify with application keys, model permissions, usage records, NVIDIA, OpenRouter and Gemini adapters, and `POST /v1/chat/completions` with streaming. Type-check passes. Its tests were not run and it was not audited in depth. Its README still says provider calls are not built, so its real state needs its own verification before anything depends on it. I found no embeddings or rerank route.

## Reuse candidates

Paths are relative to each product. "Port" means copy the idea and rewrite it in ProspectOS, not import it.

| Source | What | Target in ProspectOS | Required changes |
|---|---|---|---|
| Chat `apps/api/services/approval_policy.py` | Always-require-approval rules by category | Outreach approvals using `app/models/agents.py` `Approval` | Port. New categories for outreach; account and workspace scoping |
| Chat `services/outbound.py` | Single gate that refuses unapproved sends | Future outreach service over `app/models/outreach.py` | Port. Add suppression and consent checks, persisted attempts, no PII in logs |
| Chat `services/nvidia_service.py` `parse_classification` | Ambiguous output means "needs a human" | Reply classification (`app/models/pipeline.py`) | Port the rule only |
| Social `services/publishing_service.py`, `models.py` `approval_revision` | Edit invalidates approval | Outreach draft approvals | Port. Add a row lock and an Alembic migration |
| Social `tests/conftest.py` | Blocks all outbound network in tests | ProspectOS `apps/api/tests/` (none exist) | Copy and adapt. **Worth doing now** |
| Social `tests/integration/test_migrations.py` | Migration drift test | ProspectOS tests | Adapt. **Worth doing now** |
| Social `services/social_adapters.py` | Adapter with explicit `simulated` flag | Later sending adapters | Pattern only |

Not worth reusing: either product's auth, user or organization models, billing, knowledge storage or UI components. ProspectOS is stronger or equal on auth, tenancy and UI, and both others use a different identity model. Neither has a workflow engine or retrieval to offer.

## Conflicts and risks

| Area | Conflict |
|---|---|
| Identity | ProspectOS: account then workspace, rotating refresh cookie. Others: flat organization, bearer token in `localStorage` |
| Roles | `member` vs `AGENT` vs `EDITOR`; permission names differ |
| Tables | `users`, `conversations`, `messages`, `subscriptions` and others collide. ProspectOS already defines unused `conversations` and `messages` |
| Runtime | PostgreSQL 16 vs 15 vs SQLite; Next 16 (ProspectOS, Chat) vs 14 (Social); different dependency pins |
| Data | No shared customer key. Matching people across products by email or phone risks linking the wrong tenant's records |

Isolation rules for any integration:

1. Every call carries a verified workspace mapping set up by an owner; never trust an organization ID from the caller.
2. Service credentials per product, signed and replay-protected events, rate limits, an audit record on both sides.
3. Send the minimum: no prospect research or knowledge bases cross over by default.
4. Customer conversations stay in Chat; ProspectOS receives outcomes (replied, handoff, opted out).
5. Opt-out and deletion must propagate both ways.
6. Knowledge from one customer never enters another's prompt; no shared vector index without tenant filtering.

## Options

| | Direct integration | Independent service via API | Separate product |
|---|---|---|---|
| **Chat** complexity | High: rewrite into ProspectOS | Medium: mapping, events, two deployments | Low |
| Development estimate | 10 to 14 weeks | 3 to 4 weeks | 0 |
| Maintainability | One stack, much larger | Clear boundary | Clear, some duplication |
| Product value | Unified inbox later | Qualified prospect to conversation | None for ProspectOS |
| Security | Customer chat PII inside ProspectOS | Contained | Best |
| **Verdict** | Reject | **V2** | **Now** |
| **Social** complexity | High | Medium | Low |
| Development estimate | 8 to 10 weeks | 2 to 3 weeks | 0 |
| Product value | Weak overlap with prospecting | Shared brand context only | Stands alone |
| Security | Social tokens inside ProspectOS | Contained | Best |
| **Verdict** | Reject | Optional, after V2 | **Now** |

Estimates are for one experienced full-stack engineer and exclude making Chat (8 to 12 weeks) or Social (5 to 7 weeks) real in the first place. They are judgement, not measurement.

## Duplicated across products

Auth, organizations and roles; business profile; knowledge storage; NVIDIA client (three); approval workflow; subscriptions and billing; audit logging; design tokens and UI primitives. Tolerate this for V1. Consolidate in this order: AI access (gateway), sign-in, billing.

## Capability ownership

| Capability | ProspectOS | Chat | Social | Recommended owner |
|---|---|---|---|---|
| Market and prospect intelligence | Partial | None | None | ProspectOS |
| ICP, discovery, import | Partial | None | None | ProspectOS |
| Qualification | Not built | None | None | ProspectOS |
| Company knowledge | Website analysis with evidence | Pasted text | Pasted text, unused | Each keeps its own; ProspectOS for sales facts |
| Outreach recommendations and approval | Models only | Reply approval | Post approval | ProspectOS |
| Customer conversations, support, handoff | Models only | Simulated | None | Chat |
| WhatsApp | None | None | None | Chat |
| Email: transactional | Resend mailer | None | Brevo client, unused | Each product |
| Email: outreach | Not built | None | None | ProspectOS (later) |
| Social publishing and engagement | None | None | Simulated | Social |
| Pipeline | Models only | None | None | ProspectOS |
| Model access and usage | Own adapter | Own | Own | AI Gateway, once verified |
| Identity | Own | Own | Own | Shared service (later) |
| Billing | None | Simulated | Simulated | Shared (later) |

## V1 and V2

**V1 (ProspectOS only):** intelligence, ICP, discovery and import, profiling, qualification, company knowledge, grounded AI assistance, outreach recommendations, human approval and handoff.

**Exclude from V1:** WhatsApp, email campaigns, social publishing, any Chat or Social integration, the gateway dependency.

**V2, in order:**

1. ProspectOS calls models through the gateway (1 to 2 weeks, after the gateway is verified).
2. Shared sign-in and workspace mapping (3 to 4 weeks).
3. Chat handoff API and events (3 to 4 weeks, after Chat has a live channel).
4. Optional: Social reads approved brand context (2 to 3 weeks).

**Dependencies before any integration:** ProspectOS blockers cleared; Chat's handoff defects fixed and a real channel; agreed consent and retention policy; gateway verified.

## Do now regardless

1. Commit ProspectOS; almost all of it is uncommitted.
2. Fix Chat's conversation status and handoff defects (report 1).
3. Fix Social's type errors and unused knowledge, and correct its landing page (report 2).
4. Add rate limits to Chat and Social before either is reachable publicly.
