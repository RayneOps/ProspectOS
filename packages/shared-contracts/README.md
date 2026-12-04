# Shared contracts

Stable cross-application enums and envelopes used by `apps/web`. The backend
FastAPI OpenAPI document (exported to `openapi.json` in phase 4) is the source
of truth for endpoint shapes. When a backend enum changes, update
`apps/api/app/models/enums.py`, this package, and the web API types together.
