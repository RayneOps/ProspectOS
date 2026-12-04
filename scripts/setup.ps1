# ProspectOS local setup (Windows PowerShell).
# Creates .env from the template if missing, starts data services, and installs
# backend and frontend dependencies. It does not start the application.
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Created .env from .env.example. Replace every CHANGE_ME_* value before starting."
}

Write-Host "Starting PostgreSQL and Redis..."
docker compose up -d postgres redis
if ($LASTEXITCODE -ne 0) { throw "docker compose failed" }

Write-Host "Installing backend dependencies..."
Push-Location "apps/api"
uv sync
if ($LASTEXITCODE -ne 0) { throw "uv sync failed" }
Pop-Location

Write-Host "Installing frontend dependencies..."
Push-Location "apps/web"
if (Test-Path "package.json") {
    npm install
    if ($LASTEXITCODE -ne 0) { throw "npm install failed" }
} else {
    Write-Host "apps/web/package.json does not exist yet (phase 3). Skipping."
}
Pop-Location

Write-Host "Setup complete. Apply migrations with: cd apps/api; uv run alembic upgrade head"
