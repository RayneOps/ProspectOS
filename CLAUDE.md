# ProspectOS — agent guidance

This file is portable guidance for coding agents working in this repository.
`AGENTS.md` contains the same operating rules for OpenCode. Engineering truth
lives in `docs/engineering/`; read `HANDOVER.md` first.

## What this is

ProspectOS is an AI-native Go-To-Market Operating System owned by RayneOps.
Five workstreams: Intelligence HQ, Prospecting HQ, Outreach HQ, Pipeline HQ,
Analytics HQ. It is a real product, not a demo dashboard.

## Non-negotiable rules

1. Build actual functionality; no placeholder implementations presented as complete.
2. Never fabricate business data, prospects, research evidence, metrics, or provider success.
3. Keep the architecture modular and documented.
4. External AI and data providers are accessed only through provider adapters.
5. Never expose secrets in source, logs, API responses, or the browser.
6. Never hardcode NVIDIA model identifiers in business logic; use configuration.
7. Schema changes require Alembic migrations.
8. Authorization is enforced by the backend. Frontend guards are UX only.
9. Every customer-owned row carries account/workspace ownership.
10. Keep frontend, backend, workers, and infrastructure separated.
11. No production deployments or production database changes from this repository workflow.
12. Do not add dependencies without a documented need.
13. Do not rewrite working code without a documented reason.
14. Do not claim verification that was not executed.

## Verification policy

Phases 1–3 are implementation-only. Do not run tests, builds, lint, type checks,
or automated quality checks in those phases. Phase 4 is the designated
verification and remediation phase. Record every command actually executed and
its real result in `docs/engineering/HANDOVER.md`.

## Stack

- Web: Next.js 16 App Router, React 19, TypeScript, Tailwind CSS 4.
- API: Python 3.12, FastAPI, Pydantic 2, SQLAlchemy 2, Alembic.
- Workers: Celery 5 with Redis broker.
- Database: PostgreSQL 16, UUID primary keys, UTC timestamps.
- AI: NVIDIA NIM via `app/ai` provider abstraction.
- Auth: JWT access token (short-lived) + opaque rotating refresh token in an
  httpOnly cookie, hashed at rest.

## Conventions

- API routes live in `apps/api/app/api/v1/`; routes delegate to services.
- Domain logic lives in `apps/api/app/services/`; no business logic in routes.
- SQLAlchemy models live in `apps/api/app/models/`; schemas in `app/schemas/`.
- All list endpoints return `{items, total, page, page_size}`.
- All errors use `{error: {code, message, details, request_id}}`.
- All resource queries are scoped by `account_id` and `workspace_id`.
- Use UTC, `datetime.now(timezone.utc)`, never naive datetimes.
- Frontend API calls go through `apps/web/src/lib/api/client.ts`.
- UI copy is plain, precise, and honest about configuration state.

## Brand

RayneOps design tokens (see `docs/engineering/FRONTEND_DESIGN.md`): Obsidian
`#0B1020`, Glacier White `#F6F8FC`, Electric Cobalt `#2563EB`, Intelligence Teal
`#23C8B5`, Slate `#8794AB`. Display type Space Grotesk, interface type Inter.
Light-first with restrained premium dark sections.

## Commands

```powershell
# infrastructure
docker compose up -d postgres redis

# backend
cd apps/api
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
uv run celery -A app.worker.celery_app:celery_app worker -l INFO

# frontend
cd apps/web
npm install
npm run dev
```
