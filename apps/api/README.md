# ProspectOS API

FastAPI application, domain services, SQLAlchemy models, Alembic migrations,
NVIDIA provider abstraction, agent framework, and Celery tasks.

The complete backend is implemented in phase 2 of the engineering programme.
See `docs/engineering/HANDOVER.md` for current status.

## Commands

```powershell
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
uv run celery -A app.worker.celery_app:celery_app worker -l INFO
uv run celery -A app.worker.celery_app:celery_app beat -l INFO
```

## Layout

```
app/
  api/v1/        routers; thin HTTP layer
  core/          settings, security, errors, logging, rate limiting
  db/            engine, session, base, types
  models/        SQLAlchemy ORM models
  schemas/       Pydantic request/response contracts
  services/      domain logic and orchestration
  repositories/  query helpers
  integrations/  data, email, calendar, webhook adapters
  ai/            provider interface, NVIDIA NIM, prompts, usage
  agents/        registry, orchestrator, tools, specialist definitions
  tasks/         Celery tasks
  worker/        Celery application and beat schedule
```
