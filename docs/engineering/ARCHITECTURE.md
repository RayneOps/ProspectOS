# ProspectOS Architecture

Status: Phase 1 foundation. Implementation status is tracked in
`PROJECT_STATUS.md`; do not infer implementation from this design document.

## 1. System shape

```text
Browser
  |
  | HTTPS, JSON, Bearer access token, httpOnly refresh cookie
  v
Next.js web app (apps/web)
  |
  | REST /api/v1, X-Workspace-Id
  v
FastAPI application (apps/api)
  |            |              |
  |            |              +--> NVIDIA NIM (chat, JSON, tools, streaming,
  |            |                   embeddings, reranking) via AI provider adapter
  |            |
  |            +--> Data provider adapters (website extraction, Hunter,
  |            |    Companies House, manual entry) via provider registry
  |            |
  |            +--> Email provider adapters (Resend, SMTP) and inbound
  |                 webhook / IMAP reply ingestion
  |
  +--> PostgreSQL 16 (system of record)
  |
  +--> Redis 7
         |-- Celery broker (db 1)
         |-- Celery result backend (db 2)
         +-- rate-limit counters (db 0)

Celery worker (apps/api/app/worker) -- same codebase, separate process
Celery beat -- scheduler only, single instance
```

There is no separate microservice per workstream. Workstreams are domain modules
inside one modular monolith. This keeps transactional ownership checks and
cross-workstream workflows (discovery -> qualification -> campaign -> reply ->
opportunity) simple while the product and team are small. Queues isolate work by
latency and failure profile, not by domain deployment.

## 2. Repository layout

```text
apps/api/                 FastAPI + domain services + Celery tasks
  app/api/v1/             HTTP routers, one module per domain
  app/core/               settings, security, errors, logging, rate limiting
  app/db/                 engine, session factory, declarative base, mixins
  app/models/             SQLAlchemy models (one module per domain)
  app/schemas/            Pydantic contracts (request/response)
  app/services/           domain logic and orchestration
  app/repositories/       reusable query helpers
  app/integrations/       external adapters (data, email, calendar, webhooks)
  app/ai/                 provider interface, NVIDIA provider, usage accounting
  app/agents/             agent definitions, tool registry, orchestrator
  app/tasks/              Celery task modules
  app/worker/             Celery application and beat schedule
  alembic/                migrations
apps/web/                 Next.js App Router application
workers/celery/           operational notes and start scripts
packages/shared-contracts OpenAPI snapshot and cross-app enums
infrastructure/docker/    Dockerfiles
infrastructure/local/     local development notes
docs/engineering/         mandatory living documentation
scripts/                  setup, migration, seed, export helpers
```

## 3. Backend boundaries

- **Router layer** (`api/v1`): authentication dependencies, request parsing,
  response shaping, status codes. No business logic.
- **Service layer** (`services`): authorization-aware domain operations,
  transactions, cross-model invariants. Services accept an `ActorContext`
  (user, account, workspace, membership, permissions) and never trust IDs from
  the request without scoping the query by account and workspace.
- **Repository layer** (`repositories`): optional query helpers for complex
  filters and aggregations. Not a mandatory abstraction for simple queries.
- **Model layer** (`models`): persistence. Models do not call providers.
- **Integration layer** (`integrations`): adapters implementing provider
  contracts. No provider SDK or raw HTTP call is allowed outside this layer.
- **AI layer** (`ai`): provider-agnostic chat/embed/rerank contracts, model
  routing, retries, usage accounting, structured-output validation.
- **Agent layer** (`agents`): specialist definitions and a bounded tool loop.
  Agents call services through tools; they never query the database directly and
  never call provider SDKs directly.
- **Task layer** (`tasks`): Celery entrypoints. Tasks open their own session,
  record `BackgroundTask` state, and call the same services as the API.

## 4. Ownership model

The ownership chain is:

```text
User --< Membership >-- Account --< Workspace --< every customer-owned row
```

- `User` is an individual login identity.
- `Account` is the billing and legal boundary. V1 creates one personal account
  per registration.
- `Workspace` is the data container. V1 creates one default workspace per
  account. Future organizations can add workspaces without schema redesign.
- `Membership` joins a user to an account with a role.
- Every customer-owned table has `account_id` and, where the resource is
  workspace-scoped, `workspace_id`. Both are non-null and indexed.
- API requests select a workspace with `X-Workspace-Id`. The server verifies an
  active membership before resolving any resource. If the header is absent, the
  user's default workspace is used. If the header names a workspace the user
  cannot access, the request fails with `403 workspace_forbidden`.

Authorization rules:

| Role | Capabilities |
|---|---|
| owner | everything, including members, settings, account deletion |
| admin | manage all workstream data, integrations, campaigns, members except ownership transfer |
| member | create/edit workstream data; cannot change workspace settings, members, integrations, or launch campaigns |
| viewer | read-only access to workstream data and analytics |

Permissions are data (`roles.permissions` JSONB), not scattered `if role ==`
checks. The backend dependency `require_permission("...")` is used on every
mutating route group.

## 5. API conventions

- Prefix `/api/v1`; OpenAPI at `/docs` and `/openapi.json`.
- Bearer JWT access token, 15-minute default lifetime.
- Opaque refresh token, 30-day default lifetime, httpOnly `SameSite=Lax`
  cookie scoped to `/api/v1/auth`, rotated on every refresh, stored only as a
  SHA-256 hash.
- `X-Workspace-Id` selects the workspace; membership is validated server-side.
- Lists: `{"items": [...], "total": n, "page": 1, "page_size": 25}`.
- Errors: `{"error": {"code": "...", "message": "...", "details": ..., "request_id": "..."}}`.
- Long-running mutations return `202` with a `BackgroundTask` record.
- Idempotency: send `Idempotency-Key` on campaign launch and other consequential
  mutations; the service returns the existing task/record for a repeated key.
- UTC ISO-8601 timestamps everywhere. `Z` suffix in JSON.

## 6. Background processing

Celery queues:

| Queue | Work |
|---|---|
| `research` | website extraction, market/competitor research, segmentation |
| `prospecting` | company and contact discovery, list import |
| `enrichment` | company/contact enrichment |
| `verification` | email verification |
| `ai` | agent runs, ICP generation, personalisation, reply classification |
| `campaigns` | campaign scheduling, message sending, delivery processing |
| `replies` | IMAP sync, inbound processing |
| `analytics` | rollups, provider usage aggregation |
| `default` | small maintenance tasks |

Every long task creates/updates a `background_tasks` row keyed by a unique
`idempotency_key`. Task retries are bounded (`max_retries=3`, exponential
backoff). Sending tasks check the message's current status and the global kill
switch before calling a provider, so an at-least-once retry cannot duplicate an
email. Beat runs campaign dispatch every minute, IMAP sync every five minutes,
and analytics rollups hourly.

## 7. Frontend boundaries

- App Router route groups: `(auth)`, `(app)`, `onboarding`.
- Server components fetch only public/static content; authenticated data is
  fetched client-side through one API client because access tokens live in
  memory and refresh tokens are httpOnly cookies.
- `src/lib/api/client.ts` is the only module that performs HTTP calls. It owns
  token attachment, workspace header injection, refresh-on-401, error
  normalization, and request IDs.
- `src/lib/api/types.ts` mirrors backend schemas. Backend OpenAPI is authoritative.
- Feature components live under `src/components/<domain>/`; generic UI under
  `src/components/ui/`.
- Business rules (eligibility, scoring, sending approval) are never reimplemented
  in the browser. The UI displays server state and calls server actions.

## 8. Why these decisions

- **Modular monolith + queues**: one deployable API plus workers is the smallest
  architecture that supports the full workflow without distributed transactions.
- **Workspace IDs on every row**: makes future organizational tenancy a matter of
  adding memberships and workspaces, not migrating ownership columns.
- **Provider interfaces for AI and data**: NVIDIA is the initial provider but not
  a hard dependency in business logic; RayneOps AI Gateway can be added as a
  second AI provider, and lead-data vendors can change without rewriting
  prospecting.
- **PostgreSQL JSONB for provider payloads and versioned ICP content**: preserves
  source data and research evidence without premature normalization, while
  first-class columns cover queryable fields.
- **httpOnly refresh cookie + in-memory access token**: avoids putting a
  long-lived credential in browser storage while keeping API calls stateless.
- **Explicit campaign approval + kill switch**: autonomous agents can prepare
  outreach, but a human with `launch_campaigns` must approve and launch it, and
  the environment kill switch must be on.
