# Local infrastructure notes

The Compose file is the source of truth: `docker-compose.yml` at the repository
root.

- PostgreSQL 16: host `127.0.0.1:5434`, database `prospectos`, user `prospectos`,
  password `prospectos` (development only).
- Redis 7: host `127.0.0.1:6380`, append-only persistence.
- Named volumes: `prospectos_pgdata`, `prospectos_redisdata`.

Commands:

```powershell
docker compose up -d postgres redis
docker compose ps
docker compose logs -f postgres
docker compose down
docker compose down -v   # destructive: deletes local data
```

Native development uses these host ports via `.env`. Containers override
`DATABASE_URL`, `REDIS_URL`, and Celery URLs to service DNS names.
