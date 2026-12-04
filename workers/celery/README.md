# Celery worker operations

The Celery application lives in the shared backend package at
`apps/api/app/worker/celery_app.py` so tasks can use the same models, services,
and AI provider abstraction as the API.

## Queues

`default`, `research`, `prospecting`, `enrichment`, `verification`, `ai`,
`campaigns`, `replies`, `analytics`.

## Start (native)

From `apps/api`:

```powershell
uv run celery -A app.worker.celery_app:celery_app worker -l INFO `
  -Q default,research,prospecting,enrichment,verification,ai,campaigns,replies,analytics
```

Beat (single instance only):

```powershell
uv run celery -A app.worker.celery_app:celery_app beat -l INFO
```

## Start (Docker)

```powershell
docker compose up -d worker
docker compose --profile scheduler up -d beat
```

Do not run more than one beat instance against the same broker.

## Operational notes

- Tasks record state in `background_tasks` and `agent_runs`; broker results are
  not the system of record.
- Tasks are idempotent by `idempotency_key`. Do not remove the unique constraint.
- `acks_late` is enabled for long-running research and sending tasks. A task
  killed mid-flight may be retried; sending checks the message status and
  idempotency key before calling a provider.
- `OUTREACH_LIVE_SENDING=false` is the default kill switch. Workers will not
  call an email provider while it is false.
