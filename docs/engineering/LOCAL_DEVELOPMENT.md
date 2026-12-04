# Local Development

This guide is for a developer running ProspectOS on one machine. It is not a
production deployment guide. Production concerns are listed at the end.

## 1. Prerequisites

| Tool | Version used | Notes |
|---|---|---|
| Python | 3.12.x | `py -3.12` is available on the development machine |
| uv | 0.13.x | Python package manager and runner |
| Node.js | 24.x | Next.js 16 requires Node 20+ |
| npm | 11.x | Ships with Node 24 |
| Docker Desktop | 29.x | For PostgreSQL and Redis |
| Git | 2.53.x | |

## 2. Ports

| Service | Host port | Why |
|---|---|---|
| PostgreSQL | 5434 | 5432 and 5433 are used by other local projects |
| Redis | 6380 | Avoids a shared Redis |
| API | 8000 | |
| Web | 3000 | |
| API docs | 8000/docs | FastAPI OpenAPI UI |

Container-to-container traffic uses standard ports (`postgres:5432`,
`redis:6379`); only host mappings are non-standard.

## 3. Environment

```powershell
Copy-Item .env.example .env
```

Generate the two required secrets:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(64))"
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Put the first in `SECRET_KEY`, the second in `APP_ENCRYPTION_KEY`. Leave
`NVIDIA_API_KEY` empty until you have a key from <https://build.nvidia.com/settings>.
Leave `OUTREACH_LIVE_SENDING=false`.

## 4. Option A — native backend and web, containerised data services

### 4.1 Data services

```powershell
docker compose up -d postgres redis
docker compose ps
```

PostgreSQL: `localhost:5434`, database/user/password `prospectos`.
Redis: `localhost:6380`.

### 4.2 Backend

```powershell
cd apps/api
uv sync
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --port 8000
```

Check:

```powershell
curl.exe http://127.0.0.1:8000/health/live
curl.exe http://127.0.0.1:8000/health/ready
```

### 4.3 Worker and beat

Separate terminals, both from `apps/api`:

```powershell
uv run celery -A app.worker.celery_app:celery_app worker -l INFO `
  -Q default,research,prospecting,enrichment,verification,ai,campaigns,replies,analytics
```

```powershell
uv run celery -A app.worker.celery_app:celery_app beat -l INFO
```

Run exactly one beat process.

### 4.4 Web

```powershell
cd apps/web
npm install
npm run dev
```

Open <http://localhost:3000>.

## 5. Option B — everything in Docker

```powershell
docker compose up --build
```

This builds the API/worker image and the web image, runs migrations on API start,
and starts the worker. The beat scheduler is behind a profile:

```powershell
docker compose --profile scheduler up -d beat
```

The web container needs a `package-lock.json`; run `npm install` in `apps/web`
once before the first Docker build if it does not exist.

## 6. Database lifecycle

```powershell
cd apps/api
uv run alembic upgrade head          # apply migrations
uv run alembic current               # current revision
uv run alembic history --verbose     # history
uv run alembic downgrade -1          # one step back (local only)
```

Reset the local database completely:

```powershell
docker compose down -v
docker compose up -d postgres redis
cd apps/api
uv run alembic upgrade head
```

`docker compose down -v` deletes the local volume. Never run it against a
database you care about.

### Seed data

The seed script is optional and explicitly labelled. It creates a demo account
and example records for local UI development; it must never be presented as
discovered data and is never run automatically.

```powershell
cd apps/api
uv run python ../scripts/seed.py --confirm-demo-data
```

Phase 2 defines the final seed contents. Any generated prospect rows are tagged
`source_provider=demo_seed` and `raw_data.demo=true`.

## 7. NVIDIA configuration

1. Create a key at <https://build.nvidia.com/settings>.
2. Set `NVIDIA_API_KEY` in `.env`.
3. Keep the default model ids from `.env.example` or choose from
   `GET https://integrate.api.nvidia.com/v1/models`.
4. Restart the API and worker (settings are read at process start).
5. `GET /api/v1/ai/providers` shows whether the provider is configured. It does
   not print the key.

Without a key, AI-dependent actions return a clear `provider_not_configured`
error. Research and qualification fall back to deterministic behavior where the
design allows it; no fake AI output is produced.

## 8. Data provider configuration

| Provider | Variable | Notes |
|---|---|---|
| Manual / website-public / builtin | none | Available by default |
| Companies House | `COMPANIES_HOUSE_API_KEY` | UK companies only |
| Hunter | `HUNTER_API_KEY` | Paid credits; domain search + verification |

Provider status: `GET /api/v1/prospecting/providers`.

## 9. Email testing

- Do not set `OUTREACH_LIVE_SENDING=true` until you intend to send real mail.
- Use a sending account you control and a test recipient.
- Resend: create an API key, verify a sending domain, add a sending account in
  Settings. SMTP: use a mailbox you control.
- Inbound reply testing can use the manual ingestion endpoint or the signed
  webhook with `INBOUND_EMAIL_WEBHOOK_SECRET`.

## 10. Troubleshooting

| Symptom | Check |
|---|---|
| `connection refused` on 5434 | `docker compose ps`; PostgreSQL container healthy? |
| `password authentication failed` | `.env` `DATABASE_URL` matches Compose credentials |
| Alembic `target database is not up to date` | `uv run alembic upgrade head` |
| API starts but worker does nothing | Redis running, worker queue list includes the task queue |
| `provider_not_configured` | Set the provider key and restart |
| CORS error in browser | `CORS_ORIGINS` includes `http://localhost:3000` exactly |
| Refresh loop on login | API and web origins must both be `localhost` (not mixed `127.0.0.1`) |
| Port already in use | Change host ports in `docker-compose.yml` and `.env` together |

## 11. Production gaps (do not deploy as-is)

- No production secret manager, TLS termination, reverse proxy, or backup policy.
- Compose credentials are development defaults.
- `COOKIE_SECURE` must be true behind HTTPS.
- `OUTREACH_LIVE_SENDING` and provider credentials require an operational review.
- No container image scanning, SBOM, or dependency update automation.
- No production observability stack beyond structured logs.
