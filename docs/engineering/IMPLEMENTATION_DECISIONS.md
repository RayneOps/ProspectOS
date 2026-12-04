# Implementation Decisions

Architecture decision records. New decisions append; do not rewrite history.
Each record states context, decision, consequences, and status.

## ADR-001 — Modular monolith with asynchronous workers

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Five workstreams share customer, prospect, campaign, and pipeline
data. A microservice split would create distributed transactions for enrollment,
sending, reply matching, and analytics.

**Decision:** One FastAPI application with domain modules, plus Celery workers
running the same codebase. Queues separate latency/failure profiles.

**Consequences:** Simpler transactions and authorization. Scale is vertical or by
adding worker replicas per queue. A future split must preserve the provider and
service interfaces.

## ADR-002 — Account/workspace ownership on every customer row

**Date:** 2026-11-29
**Status:** Accepted

**Context:** V1 is individual-account-first, but organizational workspaces must
be possible without a schema rewrite.

**Decision:** Every customer-owned table has `account_id` and `workspace_id`.
Membership joins users to accounts; roles carry permissions. Workspace selection
is explicit via `X-Workspace-Id` and validated server-side.

**Consequences:** Slightly more verbose queries and indexes; no ownership
migration later. Services must enforce cross-entity workspace consistency.

## ADR-003 — Sync SQLAlchemy and sync AI HTTP client

**Date:** 2026-11-29
**Status:** Accepted

**Context:** The application is I/O-bound but not high-QPS; Celery is synchronous.
Async SQLAlchemy adds greenlet/session complexity across tasks and services.

**Decision:** Use synchronous SQLAlchemy sessions and `httpx.Client`. FastAPI
routes that touch the database are synchronous (`def`) and run in the threadpool.
The SSE chat endpoint uses a streaming `httpx` response.

**Consequences:** Simple, predictable transaction boundaries and Celery behavior.
Streaming AI is still supported at the HTTP layer. A future async migration would
be isolated to the API layer.

## ADR-004 — Access JWT + opaque rotating refresh cookie

**Date:** 2026-11-29
**Status:** Accepted

**Context:** A SPA needs persistent sessions without putting long-lived tokens in
JavaScript-accessible storage.

**Decision:** 15-minute HS256 access JWT with a session id claim; 30-day opaque
refresh token in an httpOnly `SameSite=Lax` cookie, stored hashed, rotated on
refresh, revocable per session.

**Consequences:** Reload triggers a refresh call. CORS must allow credentials for
the web origin. Logout and password changes revoke sessions. A compromised access
token is short-lived.

## ADR-005 — NVIDIA NIM as initial AI provider behind an interface

**Date:** 2026-11-29
**Status:** Accepted

**Context:** NVIDIA NIM is the initial provider; RayneOps AI Gateway is a future
provider. Model capabilities and identifiers change over time.

**Decision:** A provider protocol for chat, streaming, structured output, tools,
embeddings, and reranking. Model ids, base URLs, and capability declarations are
settings. Business logic requests model profiles, not ids.

**Consequences:** NVIDIA-specific payload details live only in
`app/ai/providers/nvidia.py`. Adding a provider is a new class plus settings.
Unknown model capabilities degrade safely or fail explicitly.

## ADR-006 — JSONB for provider payloads, research evidence, ICP content

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Provider schemas vary; ICP criteria are nested; research evidence
must be retained without over-normalizing.

**Decision:** Store raw provider payloads, research findings metadata, ICP version
content, and score components as JSONB. Promote queryable fields to columns.

**Consequences:** Flexible evolution and preserved provenance. Application-level
validation is required; analytics only query promoted columns.

## ADR-007 — Provider-agnostic prospecting with real no-vendor fallbacks

**Date:** 2026-11-29
**Status:** Accepted

**Context:** No lead-data vendor is selected. Fabricating prospects is forbidden.

**Decision:** Define discovery/enrichment/verification contracts. Ship real
`manual`, `website_public`, and `builtin` providers that work without a vendor;
ship `companies_house` and `hunter` adapters that activate with credentials.
Unconfigured providers are visible and fail clearly.

**Consequences:** The product is usable without a data contract. Paid discovery
requires credentials. The UI must communicate configuration state honestly.

## ADR-008 — Campaign approval and kill switch before sending

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Autonomous outreach can cause irreversible harm and legal exposure.

**Decision:** Campaigns require explicit human approval by a user with
`launch_campaigns`; `OUTREACH_LIVE_SENDING` must be true; suppression and daily
limits are enforced at enrollment and send time; idempotency keys prevent
duplicates. Agents can prepare but not launch or send.

**Consequences:** Extra workflow step and configuration. Safe by default in local
development. Sending providers are adapters (Resend, SMTP).

## ADR-009 — No external search provider in V1

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Market research benefits from web search, but no search vendor is
approved and scraping search engines is brittle and often against terms.

**Decision:** Research operates on user-supplied URLs and the customer's own
website evidence. A `SearchProvider` interface exists; no adapter is enabled.

**Consequences:** Market research is evidence-bounded, not open-web autonomous.
The UI must ask for sources. A future search adapter can be added without changing
research services.

## ADR-010 — ICS generation instead of calendar OAuth in V1

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Google/Microsoft OAuth requires app registration and review; meeting
workflow can be real without it.

**Decision:** Store meetings and generate ICS downloads. Define a calendar
provider interface; do not claim external calendar sync.

**Consequences:** Users can add meetings to their calendar manually. External
calendar write is a documented limitation until OAuth is configured.

## ADR-011 — Argon2id via argon2-cffi, PyJWT, Fernet

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Password hashing, token signing, and secret encryption need stable,
audited primitives without heavy frameworks.

**Decision:** Use `argon2-cffi` for passwords, `PyJWT` for access tokens, and
`cryptography.Fernet` for provider credentials at rest.

**Consequences:** Standard algorithms and small dependency surface. Encryption key
rotation requires re-encryption; documented in SECURITY.md.

## ADR-012 — Real data only, including analytics

**Date:** 2026-11-29
**Status:** Accepted

**Context:** The programme forbids mock business data presented as real.

**Decision:** Analytics aggregate persisted rows; empty workspaces show zero and
empty states. Seed scripts are explicitly labelled and only create a demo
workspace when invoked by the developer; they are never auto-run in the app.

**Consequences:** Some screens look empty until the user configures providers and
runs workflows. This is correct behavior, not a defect.

## ADR-013 — Next.js client-side data fetching for authenticated workspace data

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Access tokens are held in memory and refresh tokens are httpOnly
cookies; server components cannot access the browser's in-memory token.

**Decision:** Public/auth shells are server-rendered; authenticated workspace
screens are client components using a single API client with refresh-on-401.
Workspace state lives in React context.

**Consequences:** Clear security boundary and no token leakage into HTML. Initial
authenticated render shows skeletons. SEO is irrelevant for the authenticated app.

## ADR-014 — Local PostgreSQL on 5434 and Redis on 6380

**Date:** 2026-11-29
**Status:** Accepted

**Context:** Host ports 5432 and 5433 are already used by other local projects.

**Decision:** ProspectOS Compose maps PostgreSQL to 5434 and Redis to 6380.
Containers use service DNS and standard ports internally.

**Consequences:** `.env` for native development uses 5434/6380; Compose overrides
to internal ports. Documented in LOCAL_DEVELOPMENT.md.
