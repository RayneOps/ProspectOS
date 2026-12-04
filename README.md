# ProspectOS

ProspectOS is RayneOps' autonomous Go-To-Market Operating System: an AI-native
workspace for understanding a market, defining ICPs, discovering and qualifying
prospects, running personalised outreach, managing the resulting pipeline, and
measuring acquisition performance and cost.

This repository contains the complete local application:

| Layer | Technology | Location |
|---|---|---|
| Web application | Next.js 16, React 19, TypeScript, Tailwind CSS 4 | `apps/web` |
| API | Python 3.12, FastAPI, SQLAlchemy 2, Alembic | `apps/api` |
| Workers | Celery 5, Redis | `workers/celery` + `apps/api/app/tasks` |
| Database | PostgreSQL 16 | Docker Compose |
| AI | NVIDIA NIM through a provider abstraction | `apps/api/app/ai` |
| Shared contracts | OpenAPI snapshot and cross-app enums | `packages/shared-contracts` |

Engineering documentation lives in [`docs/engineering`](docs/engineering).
The current phase and next steps are in
[`docs/engineering/HANDOVER.md`](docs/engineering/HANDOVER.md).

## Status

See `docs/engineering/PROJECT_STATUS.md` for the authoritative, dated status.
The programme builds ProspectOS in four phases: foundation, backend, frontend,
and verification/remediation. Do not treat a module as complete unless the
status document says so.

## Quick start (native development)

Prerequisites: Python 3.12, Node.js 22+ (developed on 24), Docker Desktop,
and `uv` (recommended) or pip.

```powershell
# 1. Environment
Copy-Item .env.example .env
# Replace every CHANGE_ME_* value. Generate SECRET_KEY and APP_ENCRYPTION_KEY
# with the commands documented in .env.example.

# 2. Infrastructure only (PostgreSQL on 5434, Redis on 6380)
docker compose up -d postgres redis

# 3. Backend
cd apps/api
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000

# 4. Worker (separate terminal)
cd apps/api
uv run celery -A app.worker.celery_app:celery_app worker -l INFO -Q default,research,prospecting,enrichment,verification,ai,campaigns,replies,analytics

# 5. Frontend (separate terminal)
cd apps/web
npm install
npm run dev
```

Open <http://localhost:3000>. The API is at <http://localhost:8000>, OpenAPI at
<http://localhost:8000/docs>.

Full-container alternative:

```powershell
docker compose up --build
```

## Product workstreams

- **Intelligence HQ** — website intelligence, market and competitor research, ICPs.
- **Prospecting HQ** — provider-agnostic company/contact discovery, enrichment,
  verification, qualification, lists.
- **Outreach HQ** — campaigns, templates, sequences, personalisation, sending.
- **Pipeline HQ** — replies, conversations, opportunities, meetings, human handoff.
- **Analytics HQ** — acquisition, campaign, conversion, cost, and AI usage analytics.

## Safety

ProspectOS does not invent prospects or research evidence. External providers
that are not configured are reported as unavailable. Outbound sending is behind
an explicit campaign approval step and the `OUTREACH_LIVE_SENDING` kill switch.
See `docs/engineering/SECURITY.md` and `docs/engineering/INTEGRATIONS.md`.
