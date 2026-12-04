# Applies database migrations and starts the API, worker, and web app in
# separate PowerShell windows. Run from the repository root.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) { throw "Missing .env. Run scripts/setup.ps1 first." }

docker compose up -d postgres redis
if ($LASTEXITCODE -ne 0) { throw "docker compose failed" }

Push-Location "apps/api"
uv run alembic upgrade head
if ($LASTEXITCODE -ne 0) { throw "alembic upgrade failed" }
Pop-Location

Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\apps\api'; uv run uvicorn app.main:app --reload --port 8000"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\apps\api'; uv run celery -A app.worker.celery_app:celery_app worker -l INFO -Q default,research,prospecting,enrichment,verification,ai,campaigns,replies,analytics"
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$root\apps\web'; npm run dev"

Write-Host "Started API (8000), worker, and web (3000) in separate windows."
