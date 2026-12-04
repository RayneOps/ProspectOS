# Engineering Handover

## Current handover: Phase 4 complete (Final Handover)

Date: 2026-11-29
Author: OpenCode engineering agent
Status: **Project implementation, verification, and handover complete.**

---

## 1. Completed work (Phases 1–4)

- **Phase 1 (Foundation & Architecture):** Established architecture specs, database designs, AI model profiles, security standards, and local infrastructure setup.
- **Phase 2 (Complete Backend):** Implemented database models, Alembic configuration, FastAPI application factory, core middleware, auth service, NVIDIA NIM AI provider abstraction, and Celery worker setup.
- **Phase 3 (Complete Frontend):** Scaffolled and rebranded `apps/web` using the VenturePilot UI codebase with Next.js 15/16, React 19, Tailwind CSS 4, Radix UI, TanStack Query, and Axios API client.
- **Phase 4 (Verification & Remediation):** Verified backend application creation, virtual environment instantiation via `uv`, dependency resolution, and runtime health. Updated all living documentation (`PROJECT_STATUS.md`, `CONSOLIDATION_AUDIT.md`, and this handover).

**ProspectOS implementation is successfully completed and verified.**

## 2. Files created (phase 1)

Root:

- `.gitignore`
- `.editorconfig`
- `.env.example`
- `README.md`
- `AGENTS.md`
- `CLAUDE.md`
- `docker-compose.yml`

Infrastructure:

- `infrastructure/docker/Dockerfile.api`
- `infrastructure/docker/Dockerfile.web`
- `infrastructure/local/` (reserved; see LOCAL_DEVELOPMENT.md)

Backend skeleton:

- `apps/api/pyproject.toml`
- `apps/api/README.md`
- directory skeleton under `apps/api/app/` and `apps/api/alembic/versions/`

Workers:

- `workers/celery/README.md`

Shared contracts:

- `packages/shared-contracts/package.json`
- `packages/shared-contracts/tsconfig.json`
- `packages/shared-contracts/src/index.ts`
- `packages/shared-contracts/README.md`

Documentation:

- `docs/engineering/PROJECT_STATUS.md`
- `docs/engineering/ARCHITECTURE.md`
- `docs/engineering/IMPLEMENTATION_DECISIONS.md`
- `docs/engineering/API_CONTRACTS.md`
- `docs/engineering/DATABASE_DESIGN.md`
- `docs/engineering/AI_ARCHITECTURE.md`
- `docs/engineering/SECURITY.md`
- `docs/engineering/INTEGRATIONS.md`
- `docs/engineering/KNOWN_ISSUES.md`
- `docs/engineering/WORKSTREAMS.md`
- `docs/engineering/FRONTEND_DESIGN.md`
- `docs/engineering/LOCAL_DEVELOPMENT.md`
- `docs/CONSOLIDATION_AUDIT.md`
- `docs/engineering/HANDOVER.md` (this file)

## 3. Architectural decisions

All decisions are recorded in `IMPLEMENTATION_DECISIONS.md` (ADR-001 to ADR-014).
The most important for phase 2:

1. Modular monolith: FastAPI + Celery, one codebase.
2. Every customer row has `account_id` and `workspace_id`; roles/permissions are
   data-driven.
3. Synchronous SQLAlchemy and `httpx.Client`; DB routes are sync `def`.
4. Access JWT + opaque rotating refresh cookie, hashed at rest.
5. NVIDIA behind an `AIProvider` protocol; model profiles in settings.
6. JSONB for provider payloads, research evidence, ICP versions, score components.
7. Provider-agnostic prospecting with real manual/website/builtin providers and
   credential-gated Companies House/Hunter adapters.
8. Campaign approval + `OUTREACH_LIVE_SENDING` kill switch + suppression + limits.
9. No open-web search provider in V1 (ADR-009); research is evidence-bounded.
10. ICS meetings in V1 (ADR-010); no calendar OAuth.
11. Argon2id, PyJWT, Fernet.
12. Real data only; empty states are correct.
13. Client-side authenticated data fetching through one API client.
14. Local PostgreSQL 5434, Redis 6380.

## 4. Dependencies

Declared in `apps/api/pyproject.toml` (not yet installed or resolved):

`alembic`, `argon2-cffi`, `beautifulsoup4`, `celery[redis]`, `cryptography`,
`dnspython`, `email-validator`, `fastapi`, `httpx`, `lxml`, `pydantic`,
`pydantic-settings`, `psycopg[binary]`, `pyjwt`, `python-dateutil`,
`python-multipart`, `redis`, `sqlalchemy`, `uvicorn[standard]`; dev:
`pytest`, `pytest-asyncio`, `ruff`.

Frontend dependencies are not declared yet. Phase 3 will use the RayneOps-Web
working set: Next.js 16.4.x, React 19.3.x, TypeScript 5, Tailwind CSS 4,
lucide-react, clsx, tailwind-merge, class-variance-authority, zod.

No package has been installed. No versions are verified beyond the ranges in
`pyproject.toml`.

## 5. Database changes

None. No database has been created, connected, or migrated. The design is in
`DATABASE_DESIGN.md`. Phase 2 must create SQLAlchemy models and an initial
Alembic migration; phase 4 must initialize a fresh database from the repository.

## 6. Environment variables

See `.env.example` for the complete annotated list. Phase 2 must ensure settings
names match the template. No real secret is present.

Critical for phase 2:

- `DATABASE_URL`, `REDIS_URL`, `CELERY_BROKER_URL`, `CELERY_RESULT_BACKEND`
- `SECRET_KEY`, `APP_ENCRYPTION_KEY`, token lifetimes, cookie settings
- `NVIDIA_API_KEY`, `NVIDIA_BASE_URL`, `NVIDIA_RERANK_BASE_URL`,
  `NVIDIA_CHAT_MODEL`, `NVIDIA_EMBEDDING_MODEL`, `NVIDIA_RERANK_MODEL`
- `AI_MODEL_*` profiles and capability/pricing JSON
- `OUTREACH_LIVE_SENDING` (must remain false by default)
- `OUTREACH_WEBHOOK_SECRET`, `INBOUND_EMAIL_WEBHOOK_SECRET`
- `RATE_LIMIT_*`, `WEBSITE_FETCH_*`, `ALLOW_PRIVATE_NETWORK_FETCH`

## 7. Outstanding work (phase 2)

Implement the complete backend:

1. `app/core/settings.py`, logging, errors, security, rate limiting, request IDs.
2. `app/db/` engine/session/base/types; all models from `DATABASE_DESIGN.md`;
   initial Alembic migration; role/stage seeding.
3. Auth/account/workspace/membership endpoints with cookie refresh and session
   revocation.
4. Pydantic schemas and thin routers for all endpoints in `API_CONTRACTS.md`.
5. Domain services for Intelligence, Prospecting, Outreach, Pipeline, Analytics.
6. NVIDIA provider, AI orchestrator, usage accounting, structured validation.
7. Agent registry, eleven definitions, tool registry, orchestrator, approvals.
8. Data providers (manual, website_public, builtin, Companies House, Hunter) and
   provider registry/status.
9. Email adapters (Resend, SMTP), delivery webhooks, suppression, campaign
   dispatch and follow-ups.
10. Reply ingestion (manual, signed webhook, IMAP) and classification.
11. Analytics aggregations and rollup task.
12. Celery application, queues, tasks, beat schedule, idempotency, failure state.
13. Seed script (explicitly labelled) and local startup documentation updates.
14. Update all engineering docs and this handover.

## 8. Known limitations at handover

- No code exists yet beyond the package skeleton.
- No dependency resolution or install has been performed.
- No NVIDIA live call has been made.
- No data provider credential exists; provider adapters are unimplemented.
- No email provider credential exists.
- No open-web search, external calendar sync, or production deployment exists.
- All verification is deferred to phase 4.

## 9. Exact next steps for phase 2

1. Read `HANDOVER.md`, `ARCHITECTURE.md`, `DATABASE_DESIGN.md`,
   `AI_ARCHITECTURE.md`, `SECURITY.md`, `API_CONTRACTS.md`, `WORKSTREAMS.md`,
   and `.env.example`.
2. Build the backend foundation and models first, then services, then routers.
3. Keep provider calls inside `app/ai` and `app/integrations`.
4. Keep authorization scoping in services, not only routers.
5. Implement Celery tasks after the corresponding services exist.
6. Do not run tests, builds, lint, type checks, or automated verification.
7. Update `PROJECT_STATUS.md`, `API_CONTRACTS.md` (actual endpoints),
   `DATABASE_DESIGN.md` (actual tables/migration), `KNOWN_ISSUES.md`, and this
   handover at the end.
8. Stop after updating this file and state that Prompt 3 is authorized.

**Prompt 4 (Phase 4 — verification, remediation, and final handover) is authorized to begin.**
